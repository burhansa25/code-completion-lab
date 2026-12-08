# Final research release

## Status

The original experiment and the separate corrected robustness study are complete. The validated implementation is commit `500d68c880c29a1a4966ca3199bb7ca33dc7eb27`. The original frozen implementation is available at tag `research-frozen`. See [FINAL_RESULTS.md](FINAL_RESULTS.md), [README.md](README.md), [REPRODUCIBILITY.md](REPRODUCIBILITY.md), and [artifact index](docs/ARTIFACT_INDEX.md).

## Verification

Historical evidence: 166 regression tests and six subtests passed; 900 frozen cursors; 1,800 identical model-case records; 40,422 matching reconstructed tasks and independently reproduced scores (numeric tolerance as specified in the parity procedure). A single C file yielded 19 matching eligible cases, differing only in preparation timestamps. This is not a full native corpus rebuild.

Release assembly: DOC-05 through DOC-09 were extracted in revision order; all 64 entries across four current inventories matched (entries overlap). All ten viewer JavaScript files passed Node syntax checks. Fresh Chromium navigation was blocked by administrator policy for both local file and intercepted HTTPS navigation, before viewer rendering; no new automated browser interaction result is claimed. The researcher reported the viewer was satisfactory. The researcher subsequently verified all 61 release files locally, pushed the final branch and tags, merged through GitHub, and repeated full release verification on `main`. The post-merge content comparison against `research-final-v1.0` produced no differences.

## Artifact storage and distribution

Keep the enriched cohort directory and nine per-language viewer JS shards as local/private artifacts rather than staging their large source/prediction payloads into the release commit. The viewer requires these shards for case inspection. Keep the latest DOC-09 dashboard update and preceding base figures/viewer archive together, plus DOC-05 through DOC-08, and original CP archives in backed-up private storage. Restore by extracting the packages in revision order (base viewer, redesign, dashboard update). Verify the exact bytes with `research/reports/DOC-10-release-manifest.json`. No archive is embedded in this release package.

The source repository, documentation, frozen manifests, investigation inputs, figures and compact tables are intended for a **local/private** release. Some of these already contain corpus-derived information. Neither excluding large payloads nor passing checksums establishes permission to redistribute any material. Review upstream corpus and grammar licenses, data rights, credentials, and existing Git history before pushing to a public remote. The clean branch and research tags have been pushed; `main` was merged at `866af44`. Remote visibility and distribution permissions have not been independently verified.

## Documentation revision

The original tag `research-final-v1.0` remains unchanged. `research-final-v1.0.1` points to the post-merge snapshot `866af44`; it was already pushed before the README/evidence commit, so it was deliberately retained. `research-final-v1.0.2` points to `22b6d8ee3b5798bcaabc67305cb333f19ffb953d`; the researcher confirmed HEAD, origin/main and the peeled remote tag match, 13 compact evidence files are tracked remotely, and all 61 local release artifacts passed verification. GitHub Release publication is optional and has not been confirmed.

DOC-12 supplements that snapshot with six English explanatory guides and a main README documentation menu. Existing benchmark code, mappings, historical results and evidence bytes are unchanged. The release manifest includes the added guides and refreshed documentation checksums. The updated package is not claimed to have been installed, committed or pushed until the researcher verifies it. No tag movement or new release is required for documentation review. Case excerpts and mapping evidence are for private research use; distribution rights still need review.

## Local verification

Run `python verify_release.py` from the repository root, then `python -m pytest -q`. The verifier is read-only and does not call model APIs. Check the Git staging list before committing. Keep historical results and external assets intact.
