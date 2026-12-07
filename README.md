# DIN Compare

Search Health Canada's Drug Product Database by an eight-digit DIN or brand name and compare up to three official product records. Also search dated BC, Saskatchewan, Ontario, New Brunswick and Nova Scotia formulary snapshots by DIN or name. No API key or Worker API handler is needed.

<!-- coolcode:guide -->
A Drug Identification Number (DIN) is the eight-digit number beside DIN on a Canadian medicine package. Try Ozempic to see how one name can match several products. Pick the number on your package to compare BC, Saskatchewan, Ontario, New Brunswick and Nova Scotia listings. Pin a row of province tiles to compare another DIN. A tile counts any captured record, including a non-benefit entry. Follow the selected DIN into Shortage Diary for manufacturer reports. Use the same number in the Health Canada search, then submit to compare product details. Each result shows the provincial source edition and retrieval date. BC preserves active plan rows and Special Authority flags. Ontario retains its October 30, 2026 search edition and links its restriction criteria. Nova Scotia shows the vendor workbook’s benefit codes, combined program letters, exception status and blank fields for matched DINs. Saskatchewan identifies Exception Drug Status. New Brunswick shows plan letters, special authorization markers and the PDF page to check. A missing DIN supplies no provincial decision. Download the exact result or share its URL. The provincial guide walks through the same DIN for Ozempic, Eliquis, Peridex and Myalepta.
Use the natural-health lookup for an eight-digit NPN or DIN-HM; it searches a separate Health Canada product licence database and does not indicate provincial formulary coverage.

Use the DIN or brand to check the linked Health Product Shortages Canada service for manufacturer reports. The directory does not supply pharmacy stock counts.
Read the dated manufacturer shortage report beside an exact DIN in the plan lookup, product results or comparison. Open the official report to check for changes.
<!-- /coolcode:guide -->

## Sources and privacy

[Health Canada terminology](https://www.canada.ca/en/health-canada/services/drugs-health-products/drug-products/drug-product-database/terminology.html) explains how the manufacturer, brand, ingredients, strength, dosage form and route identify the drug product. A DIN alone does not establish current marketing status or payment eligibility.

The [official DPD API](https://health-products.canada.ca/api/documentation/dpd-documentation-en.html) supports cross-origin browser requests. Queries use `drugproduct` with `din` or `brandname`, plus the selected `status`. Choosing a product retrieves `activeingredient`, `form`, `route` and `status` by drug code. API schema responses can be either arrays or single objects; both are handled. Missing data and partial detail failures remain visible. Each selected record has a retrieval time; source `last_update_date` is not a complete change log. The [DPD information page](https://www.canada.ca/en/health-canada/services/drugs-health-products/drug-products/drug-product-database.html) explains its coverage.

Queries are sent only on submit, directly to `health-products.canada.ca`; detail calls are sequential. A five-minute in-memory cache avoids duplicates. There is no localStorage or persistent saved health history. The provincial selection is included in a shareable DIN URL; saved-formulary name searches stay local. Selecting the transfer button fills the federal field locally and includes all statuses and classes. The visitor still submits before the query goes to Health Canada. The standard CoolCode tool counter receives the tool ID only. Exported JSON contains selected product records, not a user's medical history.

## Expand or customize

Edit `config/settings.json`, then mirror its reviewed defaults into `web/settings.json` (the builder copies the config during build). Result display limits, comparison limits, timeouts and cache duration are tunable. The API host is intentionally fixed in `web/model.mjs`; changing configuration cannot turn this into an arbitrary proxy. Edit the example name buttons in web/index.html to suggest different local searches. Visitors may search any valid brand or DIN beyond the example. For ingredient-based advanced search, the tool links to Health Canada's full search interface.

## Test and publish

Run `node --test tests/*.test.mjs`, `python3 -m unittest discover -s tests -v`, `python3 scripts/build.py`. Browser tests intercept only their own test-page API requests with isolated fixtures, verifying single-object responses, missing details, hostile names, comparison and mobile layout. Published code contains no mock records. Live API requests were separately verified for DIN 00326925 and brand search.

Successful main builds deploy with GitHub Pages Actions. BC, Saskatchewan, New Brunswick and Nova Scotia records are checked weekly; Ontario’s verified snapshot is retained with its own original capture date with a separate schedule guard and independent CoolCode watchdog freshness probe. Live DPD queries remain on demand. See the respective provincial formulary and federal dataset pages for their terms.

## Provincial source capture

`python3 scripts/coverage_refresh.py` downloads [BC PharmaCare data](https://www2.gov.bc.ca/gov/content/health/practitioner-professional-resources/pharmacare/health-industry-professionals/downloadable-drug-data-files) and DPD identifier records, then joins the retained Ontario snapshot. No API keys. BC plan records are filtered by the file edition date, preserving every effective plan row and source end-date codes. `SA` requires Special Authority; `NB` is a non-benefit record. Other plans do not establish your eligibility. Quantity limits are not dosing advice. Source prices are omitted because they are not patient costs.

The initial Ontario snapshot used read-only generic-prefix searches a–z and 0–9 (two concurrent requests), validated reported result counts and preserved official restriction links. Its site-declared effective edition is separate from the retrieval date. Automated Ontario retrieval is now paused because GitHub Actions encountered a CAPTCHA; the collector retains the original snapshot and capture date. The main XML download endpoint was unavailable, so this release labels its retained public-search snapshot rather than claiming full XML/EAP coverage. All three provinces' identifiers are joined only against Health Canada's real DINs; unmatched provincial PINs/NPNs are excluded. A missing match is never a non-coverage decision.

`web/coverage-config.json` selects the default DIN and medication guides. Search is available across the complete captured index, beyond these examples. Each guide identifies one exact DIN and does not imply that all strengths or brands have the same listing. Add a medication guide only after verifying a real captured match. Stable DIN-prefix files keep refresh diffs manageable. The scheduled collector downloads the BC file, Saskatchewan text file, New Brunswick PDF, Nova Scotia workbook and federal DIN roster afresh.

The build remains offline. Failed schema checks, source fetches or tests leave the existing deployment intact. To publish: refresh, run Python/Node tests and `scripts/build.py`, then push to main. GitHub runs browser checks and deploys Pages. Commit both author and committer as `911357+jsdyer@users.noreply.github.com`; preserve valid GitHub authorization and the Actions bot identity. No ZIP handoff.

## Saskatchewan and New Brunswick

The [Saskatchewan fixed-width download](https://formulary.drugplan.ehealthsask.ca/FixedWidthFormat) supplies an effective date, product names, forms and formulary or exception status. The [New Brunswick formulary](https://www.gnb.ca/en/topic/health-wellness/nb-drug-plans/drug-plans-formulary.html) supplies a month, plan codes and special authorization markers. Check the linked original for restrictions, deletions and dates. Its PDF link rolls forward, so printed pages refer to the stated edition. Only the main drug table is indexed. Neither source is used to decide eligibility.

Install Poppler's `pdftotext` for collection only. Run `python3 scripts/coverage_refresh.py` and the normal tests and build before publishing changes on main. If a publisher changes layout, update `scripts/extra_formularies.py` and its fixtures. The offline build merges the two compressed captures by exact Health Canada DIN and retains repeated listings. Status fields prefixed `sk_` and `nb_` include the edition, successful retrieval time, source URL, hash, DIN count and excluded row count. An unavailable or invalid new file keeps that province’s previous records and date with a visible warning and a true retained flag. A later verified capture clears the flag. Build failure leaves the last deployment intact.

## Nova Scotia Pharmacare

The Tuesday collector reads the first-party [vendor workbook and formulary guide](https://www.novascotia.ca/documents/pharmacare-programs-formulary). The dated `NS Formulary` worksheet supplies the edition month. The loader omits the diabetic/ostomy supply worksheets, unmatched provincial identifiers and price fields. It keeps all exact-DIN rows, including repeated entries under different ATC codes. See the printed legend and Appendix III for codes and product-specific notes. The program names associated with F follow the formulary’s published legend.

At refresh, `scripts/coverage_refresh.py` produces a compressed, price-free provincial capture in `web/data/nova-scotia.json.gz`. During the offline build, `scripts/nova_scotia.py` joins it to the other provinces’ saved shards, extends both name and DIN search, and writes `data/coverage/status.json` with `ns_edition` (YYYY-MM), `ns_checked_at` (UTC), `ns_dins`, `ns_non_din_rows_excluded` and the source workbook’s SHA-256. An unfamiliar sheet, missing column or unknown benefit code stops publication for source review. Use `exact_guides` and `ns_example_dins` in `web/coverage-config.json` to pin another DIN to a guide or to the provincial example table.

The November 2026 drug worksheet contains 8,050 matched rows for 8,030 distinct federal DINs, including nine previously absent from the BC and Ontario captures. It contains a row with a blank benefit field for Peridex DIN 02237452. The legend defines this as no benefit under the listed programs. A missing row only means the DIN did not match this capture.

## Ontario automated-access limitation

The initial 8,421-DIN snapshot was successfully collected from the public search on November 29, 2026 (source edition October 30). Subsequent GitHub Actions requests encountered **Radware Bot Manager Captcha**. Automated Ontario requests have therefore been removed from the scheduled collector. No challenge solving, proxy workaround or network switching is used. `data/ontario-snapshot.json` retains the matched records and original date; BC refreshes never advance Ontario's date. The UI, guides and exports all disclose this limitation.

A newer Ontario snapshot requires a provider-supported download/feed or a manually obtained, permitted source export. Review its identifier join and restriction links before replacing the snapshot; do not claim a new retrieval based on a successful BC run. The initial HTML parser remains available for validating permitted saved exports, but is not called by scheduled collection. No additional API key fixes this CAPTCHA restriction.

## Natural health product lookup

The [NPN and DIN-HM lookup](https://coolcode.ca/dincompare/natural-health/) calls Health Canada’s [Licensed Natural Health Products Database API](https://health-products.canada.ca/api/documentation/lnhpd-documentation-en.html) only after submission. Medicinal ingredient requests use the internal `lnhpd_id`, not the label number. The initial example is a dated capture, not a live claim. No access key is needed.

Prefill the federal forms with `?drug=02552795#searchForm` on the tool homepage or `?npn=80067279#npn-form` on the natural-health page. The visitor submits before a request goes to Health Canada. A zero potency amount without a unit is omitted from medicinal ingredient results, following the blank field in the official licence display.

The page downloads one shared /shortagediary/data/din-summary.json and matches locally, preserving leading zeroes. This request carries no search or DIN. The archive comes from the dated Health Product Shortages Canada snapshot preserved by SORCShortages. The edition can lag current reports. No match, an unavailable archive and a resolved filing have distinct labels. Provincial eligibility and pharmacy stock are independent. Shortage Diary rebuilds the index with its existing publication. Test on the shared domain or serve the sibling build at /shortagediary/.
