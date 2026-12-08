clone HEAD: 95a285c
fixtures/m1 present in clone: False
clone path redacted as <tmp>
demo | exit 0 | 7.11 s | stdout sha256 d750947567161b4b643b50cb68f15ff696a2a761ceb57a67fa5aec005af47487
demo_json | exit 0 | 6.09 s | stdout sha256 dbed3364990a9e2b6cd2fa1ecab6739869a917448b993258e82efacb156a3852
seed | exit 0 | 1.03 s | stdout sha256 7540adbf26e4b053a889fd2dcfcebc15db8b5e073bfe4e57eaf64fd1e091ed09
check_familiar_success_r2 | exit 0 | 1.02 s | stdout sha256 bc99ec46fd22253261cb0c2310a2712752ca751741bacbeaaa5ab38dcdca5598
inspect | exit 0 | 1.03 s | stdout sha256 d4dc437d7ec22ee960faf38d3489fc4ab1767e15473898b1ce330c9e3fd40f4d
pytest | exit 0 | 63.67 s | stdout sha256 3e9d04062bb95f86346a6fde0f20d90d683883f1132d6dedf0eea7523c8e1213
import_check | rerun via script file (the first attempt exit 1 was the -c argument splitting by Start-Process, same cause as D-M5-15-1) | exit 0 | opsmem imported from <tmp>\clone\src\opsmem\__init__.py
pytest result: 49 passed, 3 skipped (reason fixtures/m1 not present (clean clone)); files test_m5_review_fixes, test_m5_demo_bundle, test_m5_cli_demo
demo --json hash equals dbed3364990a9e2b6cd2fa1ecab6739869a917448b993258e82efacb156a3852; demo: matching runs 13/13
