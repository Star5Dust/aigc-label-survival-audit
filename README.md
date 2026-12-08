# Does the label survive the feed?

Replication materials for Yuteng Yi’s web-based audit of AI-content labelling in China. The observations concern specific files, dates and delivery routes. The two CSVs can be used to reconstruct the reported counts. Original media and screenshots are excluded, so rescanning those files and independently verifying signatures are outside the scope of this release.

Collection date: **2026-12-07 (UTC)**. Eight services supplied labelled source images. Platform tests used six services. Doubao and Tongyi Wanxiang were added after the platform round.

## Files and units

| File | Unit and use |
|---|---|
| `data/samples_log.csv` | One recorded collection attempt or export variant per row. For Table 2, select `modality=image` and an obtained file. Count the eight distinct successful image services. Rows with an unavailable file record failed attempts. The marked and unmarked speech exports belong to one clip. |
| `data/platform_log.csv` | Includes individual uploads, a batch of six Douyin images, one Channels cover, a failed Bilibili upload, follow-ups and a deletion record. Separate by platform, route and record type before counting. |
| `tools/browser_scan.js` | Browser-side download capture and inspection of accessible file bytes. |
| `tools/aigc_scan.py` | Read-only metadata inspection for a file or directory; optional ffprobe for media tags. |

The logs retain the original Chinese categories. Common values include 是 (yes), 否 (no), 同上 (same observation as the preceding applicable entry), 待查/待测 (unchecked), 空 (empty field) and — or - (no applicable or recorded value). A missing observation cannot establish an absent mark. Study sample identifiers link the two logs. Provider codes are replaced consistently with local provider aliases in both files. Dates are reduced to UTC days. Collection prompts, filenames and unrestricted free-text notes are excluded or abridged. Field lengths, file sizes and study sample codes are retained. The final two administrative rows of the source platform CSV each had a surplus trailing hyphen; the release omits this extra placeholder.

## Reconstructing the comparisons

- For Weibo and Xiaohongshu, count positive `aigc_meta_after` among the six individual image records for the initial platform entry. The later Weibo notice observation concerns the opened images; the initial check concerned thumbnails.
- For Bilibili, exclude the failed upload from the full-size denominator. Compare `ContentPropagator_after` with the source record using `source_sample`. Four entries describe a rewrite and the Jimeng entry describes no rewrite. Only the Zhipu and Wenxin rows give a separate feed-derivative result in `notes`.
- For Douyin, one result summarises six delivered images. The follow-up contrasts the briefly public and always-private posts. For Channels, the one analysable file is the cover.
- Notice evidence can concern an image, a note or an entire post. Repeated note-level observations and follow-up rows are not independent image-level notices.

| Delivery route | Files with readable metadata | Observation |
|---|---:|---|
| Weibo JPEG | 5/6 | All five had rewritten propagation records and later showed an image-level notice when opened. |
| Bilibili full-size | 5/5 | Four propagation records rewritten. Jimeng retained its source record. Kling failed to upload. |
| Bilibili WebP feed | 0/2 documented | Only Zhipu and Wenxin have individual feed observations. |
| Xiaohongshu detail view | 4/6 | No added propagation information in the four retained records. The notice applied to the note. |
| Douyin work page | 0/6 | Six images in one batch. The briefly public post received a notice. |
| WeChat Channels web assistant | 0/1 cover | Only the cover thumbnail was accessible. Full-size results are unknown. |

## Column guide

Both logs use `date_utc_day` for the UTC collection day and `notes` for qualifications or follow-up observations. Blank cells can indicate a failed attempt or an unrecorded measurement. Service and product names identify organisations or products. Study codes identify audit samples; the released logs omit account identifiers, post references, media URLs and complete per-file metadata identifiers.

### Generation log

| Column(s) | Meaning |
|---|---|
| `sample_id`, `service`, `modality` | Study sample or attempt code, generation service, and medium. |
| `file_format`, `width`, `height`, `bytes` | Export format, pixel dimensions and file size. For plain text, the size cell gives a character count. |
| `aigc_meta`, `meta_location` | Whether an Annex E record was detected and where it was stored. |
| `Label`, `ContentProducer`, `ContentPropagator` | Recorded label value and the producer and propagator named in the record, represented by aliases or public product names. |
| `ProduceID_len`, `ReservedCode1_empty` | Producer identifier length in characters and the status of the first reserved field (empty, null or a description of its contents). |
| `c2pa` | Presence of C2PA byte markers in the inspection. |
| `explicit_label`, `explicit_label_text`, `explicit_text_height_pct_shortside` | Observation of a visible, audible or interface notice, its wording or description, and estimated text height as a percentage of the shorter image side when measured. |

### Platform log

| Column(s) | Meaning |
|---|---|
| `platform`, `post_visibility`, `ai_declared` | Platform or follow-up record type, post audience during observation, and author's declaration at upload. |
| `source_sample`, `uploaded_file` | Study sample code or batch description, and description of the upload. |
| `served_variant`, `served_format`, `served_bytes` | Delivery route, returned format, and byte count or batch range. A failed upload is recorded in the route column. |
| `aigc_meta_after` | Detection of Annex E metadata in the examined copy or batch. |
| `ContentProducer_after`, `ContentPropagator_after` | Producer and propagator observations in the delivered record, including retained or rewritten status where known. |
| `PropagateID_len_after` | Delivered propagation identifier length in characters. |
| `ReservedCode1_after`, `ReservedCode2_after` | Status, length or structural description of the delivered reserved fields. |
| `platform_ai_prompt_shown` | Human-facing notice, including its scope, timing or wording when recorded. |

## Running the scanners

From the repository root, run `python tools/aigc_scan.py PATH` on your own test media. To save scanner output, append `--csv OUTPUT.csv`. The output may include original paths and full metadata identifiers. Review it before sharing. The scanner can identify structures and byte markers; it does not authenticate signatures or establish a legal violation.

In a browser developer console on a page displaying your test media, run the contents of `tools/browser_scan.js` before triggering a download. Use `await __scanBlobs()` for captured downloads or `await __scanImgs()` for eligible page images. For a known byte array, use `__scanBytes(bytes)`. The bounded UTF-8 search returns the first matching record. Browser access restrictions and unsupported encodings can affect detection.

For the Yuanbao signature check, install the Python dependency and supply your own original Yuanbao PNG containing the two TC260PG signing records:

```sh
python -m pip install -r requirements.txt
python tools/yuanbao_sig_check.py YOUR_YUANBAO.png
```

The script tests candidate SM3 bindings and SM2 signature encodings. A successful signature check establishes consistency under the embedded public key. Authenticating the signer requires an independently trusted key. The general Python scanner uses the standard library, with optional external `ffprobe` for audio and video tags. Browser scanner output can include download names and metadata from your session. Keep raw scanner output private.

## Citation and AI use

Yi, Yuteng (2026). *Does the label survive the feed? A field audit of China's AI-content labelling regime one year on, and what it means for Article 50 of the EU AI Act*. Manuscript, publication venue pending. When citing the replication materials, include the repository and commit used.

Claude wrote metadata-parsing scripts and operated web interfaces under the author's direction. Codex prepared the de-identified replication package and cross-checked the logs against the manuscript.

## Reuse

Code and documentation are licensed under MIT (see `LICENSE`). The two CSV datasets are licensed under [Creative Commons Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/). Credit Yuteng Yi, link to the licence and indicate any changes.
