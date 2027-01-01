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


### Contact-header update

`scripts/add_resume_phone.py` accepts only the exact corrected-date PDF inputs and adds the owner-authorized telephone number and `tel:` annotation using the existing embedded Inter font. It verifies all original links, two pages, original portrait, formatting, and all pixels outside the new header region. Run it with the four corrected PDFs and `data/resumes.json` into a separate staging directory, then copy the validated PDFs and generated manifest into this repository.

### Experience and leadership profile

`scripts/update_resume_experience.py` takes the four exact phone-header PDFs and replaces the existing experience metrics with the owner-confirmed software development (24), engineering (18), project management and consulting (15), and engineering leadership and management (12) years. The leadership version also replaces the top professional profile with the owner-approved strengths-based leadership philosophy while preserving the factual career summary. It calculates line breaks from the original embedded font glyph widths, shifts only the necessary page-one content using exact leading, checks text and link equality elsewhere, verifies the header/portrait/watermark/footer and entire page two are raster-identical, and fails if content approaches the footer or exceeds text bounds.

### CommonWealth Collective domain migration

`scripts/update_resume_collective_domain.py` accepts the exact four revised PDFs above and changes both CommonWealth Collective URI annotations per résumé to the owner's new canonical `https://commonwealthcollective.org/` URL. The visible organization-name label is unchanged. It verifies all other hyperlinks and unchanged metadata, page geometry, extracted text, and full-page 2× raster equality. The new release manifest records the final PDF bytes.

### GrayMatter chronology and leadership résumé correction

The owner confirmed GrayMatter Robotics as Sr. Staff Engineer, November 2022 – present. The four public PDF files apply that title and date and include CUDA and OpenCL in the technical foundation. The engineering leadership PDF opens with the owner’s exact lowercase “with 12 years’ experience building and transforming engineering departments” wording and additionally uses CODE SAMPLE and Founder and Executive Director, CommonWealth Collective, plus COMMUNITY AND VOLUNTEERING with pipe-separated roles, and displays commonwealthcollective.org rather than the organization name in its contact header. Reproduce the vector-only changes with `scripts/update_resume_graymatter.py` (PyMuPDF 1.26.6) and the immediately preceding release's PDFs and manifest. The script preserves every other extracted line, metadata, page geometry, hyperlink target and rendered row outside the edited text bands.
