#!/usr/bin/env python3
"""aigc_scan.py — 检查文件中的 AI 生成内容隐式标识（GB 45438-2025 附录 E 元数据）及其他来源信号。

用法:  python aigc_scan.py 文件或文件夹 [...] [--csv 输出.csv]

检查内容（只读，不修改文件）:
  1. GB 45438 元数据: 任何位置含 "AIGC" 键的 JSON（PNG 文本块、JPEG EXIF/XMP、MP4/MOV 元数据、
     ID3/音频标签、PDF/Office 文档属性等），解析出 Label/ContentProducer/ProduceID/
     ContentPropagator/PropagateID 等字段；
  2. C2PA / Content Credentials 迹象（JUMBF 'jumb'/'c2pa' 标记）；
  3. IPTC DigitalSourceType = trainedAlgorithmicMedia 等 AI 来源声明；
  4. 结构化读取: PNG 文本块、JPEG APP 段（EXIF/XMP）、视频音频用 ffprobe 读容器标签。
显式标识（画面角标、语音提示）需要人工或 OCR 判断，本脚本不处理。
依赖: Python 3.8+；视频音频结构化读取需要 ffprobe（没有也能做原始字节扫描）。
"""
import sys, os, re, json, zlib, struct, subprocess, csv, hashlib, zipfile, io

FIELDS = ["Label", "ContentProducer", "ProduceID", "ReservedCode1",
          "ContentPropagator", "PropagateID", "ReservedCode2"]
MAX_READ = 512 * 1024 * 1024


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()[:16]


def extract_json_objects(text):
    """从文本中找出所有包含 AIGC 的 JSON 片段并尝试解析。"""
    out = []
    for m in re.finditer(r'AIGC|"Label"|Label=|ContentProducer|ContentPropagator', text):
        # 向前找最近的 '{'，向后做括号匹配
        start = text.rfind('{', max(0, m.start() - 600), m.start() + 1)
        if start < 0:
            continue
        depth = 0
        for i in range(start, min(len(text), start + 8000)):
            c = text[i]
            if c == '{':
                depth += 1
            elif c == '}':
                depth -= 1
                if depth == 0:
                    frag = text[start:i + 1]
                    out.append(frag)
                    break
    parsed = []
    for frag in out:
        cand = [frag, frag.replace('&quot;', '"'), frag.replace('\\"', '"')]
        for c in cand:
            try:
                obj = json.loads(c)
                parsed.append(obj)
                break
            except Exception:
                continue
        else:
            # 宽松解析: 逐字段正则
            d = {}
            for k in FIELDS:
                mm = re.search(r'["\']?%s["\']?\s*[:=]\s*["\']?([^"\',}]*)' % k, frag)
                if mm:
                    d[k] = mm.group(1)
            if d:
                parsed.append({"AIGC": d, "_loose": True})
    return parsed


def normalise(obj):
    if isinstance(obj, dict):
        if "AIGC" in obj:
            inner = obj["AIGC"]
            if isinstance(inner, str):
                try:
                    inner = json.loads(inner)
                except Exception:
                    return None
            if isinstance(inner, dict):
                return {k: inner.get(k) for k in FIELDS if k in inner}
        if any(k in obj for k in FIELDS):
            return {k: obj.get(k) for k in FIELDS if k in obj}
    return None


def png_chunks(data):
    res = []
    if not data.startswith(b'\x89PNG\r\n\x1a\n'):
        return res
    p = 8
    while p + 8 <= len(data):
        ln, typ = struct.unpack('>I4s', data[p:p + 8])
        body = data[p + 8:p + 8 + ln]
        t = typ.decode('latin1')
        if t == 'tEXt':
            k, _, v = body.partition(b'\0')
            res.append(("PNG tEXt:" + k.decode('latin1'), v.decode('latin1', 'replace')))
        elif t == 'zTXt':
            k, _, rest = body.partition(b'\0')
            try:
                res.append(("PNG zTXt:" + k.decode('latin1'), zlib.decompress(rest[1:]).decode('utf-8', 'replace')))
            except Exception:
                pass
        elif t == 'iTXt':
            k, _, rest = body.partition(b'\0')
            comp, meth = rest[0], rest[1]
            rest = rest[2:]
            lang, _, rest = rest.partition(b'\0')
            tk, _, txt = rest.partition(b'\0')
            try:
                txt = zlib.decompress(txt) if comp else txt
            except Exception:
                pass
            res.append(("PNG iTXt:" + k.decode('latin1'), txt.decode('utf-8', 'replace')))
        elif t in ('eXIf', 'caBX'):
            res.append(("PNG " + t, body.decode('latin1', 'replace')))
        p += 12 + ln
        if t == 'IEND':
            break
    return res


def jpeg_segments(data):
    res = []
    if not data.startswith(b'\xff\xd8'):
        return res
    p = 2
    while p + 4 <= len(data) and data[p] == 0xFF:
        marker = data[p + 1]
        if marker in (0xD9, 0xDA):
            break
        ln = struct.unpack('>H', data[p + 2:p + 4])[0]
        body = data[p + 4:p + 2 + ln]
        if 0xE0 <= marker <= 0xEF or marker == 0xFE:
            name = "JPEG APP%d" % (marker - 0xE0) if marker != 0xFE else "JPEG COM"
            if body.startswith(b'http://ns.adobe.com/xap/1.0/'):
                name += " (XMP)"
            elif body.startswith(b'Exif'):
                name += " (EXIF)"
            elif body[:4] == b'JP\x00\x00' or b'jumb' in body[:64]:
                name += " (JUMBF/C2PA)"
            res.append((name, body.decode('utf-8', 'replace')))
        p += 2 + ln
    return res


def ffprobe_tags(path):
    try:
        r = subprocess.run(["ffprobe", "-v", "quiet", "-print_format", "json",
                            "-show_format", "-show_streams", path],
                           capture_output=True, timeout=60)
        j = json.loads(r.stdout.decode('utf-8', 'replace') or "{}")
    except Exception:
        return []
    res = []
    for k, v in (j.get("format", {}).get("tags", {}) or {}).items():
        res.append(("ffprobe format tag:" + k, str(v)))
    for s in j.get("streams", []) or []:
        for k, v in (s.get("tags", {}) or {}).items():
            res.append(("ffprobe stream%d tag:%s" % (s.get("index", -1), k), str(v)))
    return res


def office_props(data):
    res = []
    try:
        z = zipfile.ZipFile(io.BytesIO(data))
    except Exception:
        return res
    for n in z.namelist():
        if n.startswith('docProps/') or n.endswith('.xml') and 'custom' in n:
            try:
                res.append(("OOXML " + n, z.read(n).decode('utf-8', 'replace')))
            except Exception:
                pass
    return res


def scan(path):
    size = os.path.getsize(path)
    with open(path, 'rb') as f:
        data = f.read(min(size, MAX_READ))
    places = png_chunks(data) + jpeg_segments(data) + office_props(data)
    ext = os.path.splitext(path)[1].lower()
    if ext in ('.mp4', '.mov', '.m4a', '.m4v', '.mp3', '.wav', '.flac', '.aac', '.ogg', '.webm', '.mkv', '.avi'):
        places += ffprobe_tags(path)
    found = []
    seen = set()
    for where, text in places:
        if 'AIGC' in text or any(k in text for k in ('ContentProducer', 'ProduceID')):
            for obj in extract_json_objects(text):
                n = normalise(obj)
                if n:
                    key = json.dumps(n, sort_keys=True, ensure_ascii=False)
                    if key not in seen:
                        seen.add(key)
                        found.append((where, n))
    # 原始字节扫描（兜底，捕获未知容器位置）
    raw = data.decode('latin1')
    if 'AIGC' in raw:
        for enc in ('utf-8', 'utf-16-le', 'utf-16-be'):
            try:
                txt = data.decode(enc, 'ignore')
            except Exception:
                continue
            for obj in extract_json_objects(txt):
                n = normalise(obj)
                if n:
                    key = json.dumps(n, sort_keys=True, ensure_ascii=False)
                    if key not in seen:
                        seen.add(key)
                        found.append(("raw-bytes(%s)" % enc, n))
    c2pa = (b'c2pa' in data) or (b'jumb' in data and b'jumd' in data)
    iptc_ai = bool(re.search(rb'trainedAlgorithmicMedia|compositeWithTrainedAlgorithmicMedia|algorithmicMedia', data))
    other_ai = sorted(set(m.decode('latin1') for m in re.findall(
        rb'(?i)(?:made with ai|ai[ _-]?generated|synthid|openai|midjourney|stable diffusion|parameters\x00|prompt\x00)', data)))[:10]
    return {
        "file": path, "bytes": size, "sha256_16": sha256(path),
        "aigc_found": bool(found), "aigc_count": len(found),
        "aigc_locations": "; ".join(w for w, _ in found),
        "aigc_fields": json.dumps([n for _, n in found], ensure_ascii=False),
        "c2pa_marker": c2pa, "iptc_ai_source": iptc_ai,
        "other_ai_strings": "|".join(other_ai),
    }


def main(argv):
    out_csv = None
    if '--csv' in argv:
        i = argv.index('--csv'); out_csv = argv[i + 1]; argv = argv[:i] + argv[i + 2:]
    files = []
    for a in argv:
        if os.path.isdir(a):
            for root, _, fs in os.walk(a):
                files += [os.path.join(root, f) for f in sorted(fs)]
        else:
            files.append(a)
    rows = [scan(f) for f in files]
    for r in rows:
        print("%s\n  AIGC元数据: %s %s\n  字段: %s\n  C2PA: %s  IPTC-AI: %s  其他: %s" % (
            r["file"], "有" if r["aigc_found"] else "无", r["aigc_locations"],
            r["aigc_fields"], r["c2pa_marker"], r["iptc_ai_source"], r["other_ai_strings"]))
    if out_csv and rows:
        with open(out_csv, 'w', newline='', encoding='utf-8-sig') as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            w.writeheader(); w.writerows(rows)
        print("写入", out_csv)


if __name__ == '__main__':
    if len(sys.argv) < 2:
        print(__doc__); sys.exit(1)
    main(sys.argv[1:])
