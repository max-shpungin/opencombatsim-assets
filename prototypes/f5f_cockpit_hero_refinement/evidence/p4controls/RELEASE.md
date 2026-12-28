# F-5F image provenance

Max approved the [installed model](../../pass4_approval.json) on the fourth pass. The current [review record](../../production_review.json) preserves that decision separately from automated release validation.

The [original inventory](reference_diagnostic.json) covered 11,165 image occurrences, representing 7,182 different byte sequences. Of 1,712 reference records, seven photographs produced 26 distinct visual matches at 37 file paths. None matched by SHA-256. No GLB or HTML image was flagged. The [original finisher](reference_reproduction.json) reproduced the 37 alerts on those files and the control delivery set. The earlier diagnostic and reproduction scripts describe the original tool version. Preserve their reports.

All 26 renders were compared against the seven source images. The horizontal brightness comparison mistook the following shapes for one another.

| Rendered subject | Reference subject |
| --- | --- |
| B-8 grip renders and a panel fastener | Three aircraft seen from below |
| Harness straps, post, scope housing, wall opening and fastener | B-8 grip on a white background |
| Hose fitting and horizontal panel brace | Passenger train |
| Support posts, shelf and lip | Engine nozzle |
| Coiled wire | Bunker doorway |
| Plain sidewall | Aircraft leaving the runway |

The grip renders still match the two exact digests from the completed B-8 receipt. The same shoulder image occurs at eight paths spanning earlier and later installations. The [diagnostic](reference_diagnostic.json) records each path, both SHA-256 values, region, hash pair and distance.

The original check stopped on the first hit in each image. After the [initial retest](reference_retest.json), the full check found another region in the same plain wall view. It paired the top right quarter with the bunker photo, distance 3. Shared left-to-right illumination dominated both the horizontal hash and overall luminance correlation (0.858). Removing the column averages left only 0.077 correlation in the vertical detail. Regression tests pair a similarly shaded surface with an unrelated checkered one and a genuine copy.

Run `python -B pass4/reference_retest.py` against the local study vault to repeat the [27 paired tests](reference_final.json). Each original photograph must trigger a rejection both with the byte comparison and through the visual check alone. The unrelated render must pass. No source photograph is written to the delivery. The project-wide tests in `tools/proto/test_reference_scan.py` also exercise resampling, recompression, letterboxed tiles, duplicate names and embedded images.

These are focused checks. The complete production command independently scans all delivered files, prerequisite changes, declared packs and local studies on each invocation. No photograph, path, task or digest is exempt.
