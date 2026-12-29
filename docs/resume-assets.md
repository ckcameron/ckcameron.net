# Public résumé assets

Four tailored two-page PDFs are distributed through the Career page. The source of the verified hashes and sizes is `data/resumes.json`; `scripts/verify_resume_assets.py` verifies the actual files before delivery.

The owner corrected the AWS employment range to **July 2017 – October 2022** and required the prior excluded employer to be absent from all public résumés. The correction preserves the original vector typography, headshot, logo/watermark, page sizes, page-2 pixels, links, original metadata and all other employment content.

The original four PDFs are tracked in the public repository at commit `2be123caa0cd0ce1eb9ba891f8ec6d7c4fd69fc2`; the reviewed one-time correction is reproducible using `scripts/update_resume_dates.py` and PyMuPDF 1.26.6, without substituting fonts or rasterizing. Supply the original files in a separate directory to the script, with the current manifest and a separate output directory. The script verifies every original PDF hash, text extraction, full unchanged page 2 raster, unchanged page-1 header/footer raster, exact remaining text, links/metadata, and right-aligned date geometry before publishing any output. Repeating the same inputs produces byte-identical output.

```sh
python -m pip install PyMuPDF==1.26.6
mkdir -p /tmp/original-resume-pdfs /tmp/corrected-resume-pdfs
for file in site/assets/resumes/*.pdf; do
  git show "2be123caa0cd0ce1eb9ba891f8ec6d7c4fd69fc2:$file" > "/tmp/original-resume-pdfs/${file##*/}"
done
cp data/resumes.json /tmp/resume-manifest.json
python scripts/update_resume_dates.py --input /tmp/original-resume-pdfs --output /tmp/corrected-resume-pdfs --manifest /tmp/resume-manifest.json
```

Use the released PDFs, not a rebuilt browser screenshot or downloaded third-party copy. The publication manifest is the authoritative checksum list.
