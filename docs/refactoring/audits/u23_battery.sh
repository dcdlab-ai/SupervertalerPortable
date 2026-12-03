#!/bin/bash
# Динамическая батарея BATCH U2.3 (по образцу u20_battery.sh):
# smoke (batch8-13, 40 items), сьюты c1/c2/c3/c11/i1/i2/tbl1/tbl12/charact,
# t2 (3 сьюта), tm1, tm1_1, tm2, tm3, tm31, tm4, tm5, tm6, tm61, tm70 AFTER,
# tm71, tm72, tm73, tm74, tm741, u21 (regression), u20 (sidecar/bom/prompt_actions),
# p21/p22/p23/p211/p212/p215/p216 (полное приложение),
# u22 (pidcheck / superlookup / chat), regress (common+termbase), e2e.
cd /e/Dev/SupervertalerPortable
A=/e/Dev/SupervertalerPortable/docs/refactoring/audits
S=/e/Dev/Work_temp/SupervertalerPortable/u23/battery
PY=E:/Dev/python-embed/python.exe
TAG=u23
mkdir -p $S/out
mkdir -p $S/stage-regress/inputs
mkdir -p $S/stage-regress/iso
cp $A/fixtures/regress_inputs/* $S/stage-regress/inputs/ 2>/dev/null

kill_leftovers() {
  powershell -NoProfile -ExecutionPolicy Bypass -File 'E:\Dev\Work_temp\SupervertalerPortable\refactoring\batch-p1b\kill_leftovers.ps1' >/dev/null 2>&1
  sleep 2
}
run() { timeout 480 "$@"; }

echo "=== smoke (batch8-13, 40 items) ==="
run $PY -u $A/batch-p1b_batch8-13_code_tools_smoke.py . $S/stage-smoke $TAG > $S/out/smoke_$TAG.log 2>&1
echo "smoke exit=$?"; kill_leftovers

echo "=== c1 (33) ==="
run $PY -u $A/c1_prompt_echo_tests.py > $S/out/c1_$TAG.log 2>&1
echo "c1 exit=$?"; kill_leftovers

echo "=== c2 (75) ==="
run $PY -u $A/c2_context_overflow_tests.py > $S/out/c2_$TAG.log 2>&1
echo "c2 exit=$?"; kill_leftovers

echo "=== c3 (86) ==="
run $PY -u $A/c3_prompt_leaks_tests.py > $S/out/c3_$TAG.log 2>&1
echo "c3 exit=$?"; kill_leftovers

echo "=== c11 (15) ==="
run $PY -u $A/c11_report_dialog_tests.py > $S/out/c11_$TAG.log 2>&1
echo "c11 exit=$?"; kill_leftovers

echo "=== i1 (94) ==="
run $PY -u $A/i1_tagged_text_tests.py > $S/out/i1_$TAG.log 2>&1
echo "i1 exit=$?"; kill_leftovers

echo "=== i2 (39) ==="
run $PY -u $A/i2_tagged_text_export_tests.py > $S/out/i2_$TAG.log 2>&1
echo "i2 exit=$?"; kill_leftovers

echo "=== tbl1 (109) ==="
run $PY -u $A/tbl1_md_table_cells_tests.py > $S/out/tbl1_$TAG.log 2>&1
echo "tbl1 exit=$?"; kill_leftovers

echo "=== tbl12 (70) ==="
run $PY -u $A/tbl12_table_import_export_tests.py > $S/out/tbl12_$TAG.log 2>&1
echo "tbl12 exit=$?"; kill_leftovers

echo "=== charact (24/24) ==="
run $PY -u $A/tbl12_import_builder_charact_tests.py > $S/out/charact_$TAG.log 2>&1
echo "charact exit=$?"; kill_leftovers

echo "=== t2 (31+10+12) ==="
export T2_STAGE=$S/stage-t2-run001
rm -rf $T2_STAGE
run $PY -u $A/t2_tm_double_write_tests.py > $S/out/t2_double_write_$TAG.log 2>&1
echo "t2 double-write exit=$?"; kill_leftovers
run $PY -u $A/t2_console_quickedit_tests.py > $S/out/t2_quickedit_$TAG.log 2>&1
echo "t2 quickedit exit=$?"; kill_leftovers
run $PY -u $A/t2_faulthandler_tests.py > $S/out/t2_faulthandler_$TAG.log 2>&1
echo "t2 faulthandler exit=$?"; kill_leftovers

echo "=== tm1 suite ==="
run $PY -u $A/tm1_delete_selected_tests.py > $S/out/tm1_suite_$TAG.log 2>&1
echo "tm1 suite exit=$?"; kill_leftovers

echo "=== tm1_1 integrity suite ==="
run $PY -u $A/tm1_1_integrity_tests.py > $S/out/tm1_1_suite_$TAG.log 2>&1
echo "tm1_1 suite exit=$?"; kill_leftovers

echo "=== tm2 suite ==="
export TM2_PROFILE_DIR=$S/stage-tm2-suite
run $PY -u $A/tm2_browse_all_tests.py > $S/out/tm2_suite_$TAG.log 2>&1
echo "tm2 suite exit=$?"; kill_leftovers

echo "=== tm3 suite ==="
export TM3_PROFILE_DIR=$S/stage-tm3-suite
run $PY -u $A/tm3_browse_all_tests.py > $S/out/tm3_suite_$TAG.log 2>&1
echo "tm3 suite exit=$?"; kill_leftovers

echo "=== tm31 suite ==="
export TM31_STAGE_DIR=$S/stage-tm31-suite
run $PY -u $A/tm31_browse_all_tests.py > $S/out/tm31_suite_$TAG.log 2>&1
echo "tm31 suite exit=$?"; kill_leftovers

echo "=== tm4 suite ==="
export TM4_STAGE_DIR=$S/stage-tm4-suite
run $PY -u $A/tm4_inplace_tests.py > $S/out/tm4_suite_$TAG.log 2>&1
echo "tm4 suite exit=$?"; kill_leftovers

echo "=== tm5 suite ==="
export TM5_STAGE_DIR=$S/stage-tm5-suite
run $PY -u $A/tm5_import_tests.py > $S/out/tm5_suite_$TAG.log 2>&1
echo "tm5 suite exit=$?"; kill_leftovers

echo "=== tm6 suite ==="
export TM6_STAGE_DIR=$S/stage-tm6-suite
run $PY -u $A/tm6_tests.py > $S/out/tm6_suite_$TAG.log 2>&1
echo "tm6 suite exit=$?"; kill_leftovers

echo "=== tm61 suite ==="
export TM61_STAGE_DIR=$S/stage-tm61-suite
run $PY -u $A/tm61_tests.py > $S/out/tm61_suite_$TAG.log 2>&1
echo "tm61 suite exit=$?"; kill_leftovers

echo "=== tm70 lifecycle AFTER ==="
export TM70_STAGE_DIR=$S/stage-tm70-suite
export TM70_EXPECT=AFTER
run $PY -u $A/tm70_recon_lifecycle.py > $S/out/tm70_after_$TAG.log 2>&1
echo "tm70 after exit=$?"; kill_leftovers
unset TM70_EXPECT

echo "=== tm71 suite ==="
export TM71_STAGE_DIR=$S/stage-tm71-suite
run $PY -u $A/tm71_tests.py > $S/out/tm71_suite_$TAG.log 2>&1
echo "tm71 suite exit=$?"; kill_leftovers

echo "=== tm72 suite ==="
export TM72_STAGE_DIR=$S/stage-tm72-suite
run $PY -u $A/tm72_tests.py > $S/out/tm72_suite_$TAG.log 2>&1
echo "tm72 suite exit=$?"; kill_leftovers

echo "=== tm73 suite ==="
export TM73_STAGE_DIR=$S/stage-tm73-suite
run $PY -u $A/tm73_tests.py > $S/out/tm73_suite_$TAG.log 2>&1
echo "tm73 suite exit=$?"; kill_leftovers

echo "=== tm74 suite ==="
export TM74_STAGE_DIR=$S/stage-tm74-suite
run $PY -u /e/Dev/Work_temp/SupervertalerPortable/refactoring/tm74/tm74_tests.py > $S/out/tm74_suite_$TAG.log 2>&1
echo "tm74 suite exit=$?"; kill_leftovers

echo "=== tm741 suite ==="
export TM741_STAGE_DIR=$S/stage-tm741-suite
run $PY -u $A/tm741_tests.py > $S/out/tm741_suite_$TAG.log 2>&1
echo "tm741 suite exit=$?"; kill_leftovers

echo "=== u21 regression suite (self-contained JAR fixture) ==="
run $PY -u $A/u21_tests.py > $S/out/u21_suite_$TAG.log 2>&1
echo "u21 suite exit=$?"; kill_leftovers

echo "=== u22 no-Qt suites ==="
run $PY -u $A/u22_pidcheck_tests.py > $S/out/u22_pidcheck_$TAG.log 2>&1
echo "u22 pidcheck exit=$?"

echo "=== u20 no-Qt suites ==="
run $PY -I -u /e/Dev/Work_temp/SupervertalerPortable/u20/u20_sidecar_tests.py > $S/out/u20_sidecar_$TAG.log 2>&1
echo "u20 sidecar exit=$?"
run $PY -I -u /e/Dev/Work_temp/SupervertalerPortable/u20/u20_bom_tests.py > $S/out/u20_bom_$TAG.log 2>&1
echo "u20 bom exit=$?"
run $PY -I -u /e/Dev/Work_temp/SupervertalerPortable/u20/u20_prompt_actions.py > $S/out/u20_prompts_$TAG.log 2>&1
echo "u20 prompts exit=$?"

echo "=== u20 full-app probes ==="
run $PY -u /e/Dev/Work_temp/SupervertalerPortable/u20/p21_profiles_tests.py > $S/out/p21_$TAG.log 2>&1
echo "p21 exit=$?"; kill_leftovers
run $PY -u /e/Dev/Work_temp/SupervertalerPortable/u20/p22_sort_export.py /e/Dev/SupervertalerPortable > $S/out/p22_$TAG.log 2>&1
echo "p22 exit=$?"; kill_leftovers
run $PY -u /e/Dev/Work_temp/SupervertalerPortable/u20/p23_atomic_save.py /e/Dev/SupervertalerPortable > $S/out/p23_$TAG.log 2>&1
echo "p23 exit=$?"; kill_leftovers
run $PY -u /e/Dev/Work_temp/SupervertalerPortable/u20/p211_add_term.py > $S/out/p211_$TAG.log 2>&1
echo "p211 exit=$?"; kill_leftovers
run $PY -u /e/Dev/Work_temp/SupervertalerPortable/u20/p212_termlens.py /e/Dev/SupervertalerPortable > $S/out/p212_$TAG.log 2>&1
echo "p212 exit=$?"; kill_leftovers
run $PY -u /e/Dev/Work_temp/SupervertalerPortable/u20/p215_close.py > $S/out/p215_$TAG.log 2>&1
echo "p215 exit=$?"; kill_leftovers
run $PY -u /e/Dev/Work_temp/SupervertalerPortable/u20/p216_measure.py /e/Dev/SupervertalerPortable > $S/out/p216_$TAG.log 2>&1
echo "p216 exit=$?"; kill_leftovers

echo "=== u22 full-app suites ==="
export U22_STAGE_DIR=$S/stage-u22-superlookup
run $PY -u $A/u22_superlookup_tests.py > $S/out/u22_superlookup_$TAG.log 2>&1
echo "u22 superlookup exit=$?"; kill_leftovers
unset U22_STAGE_DIR
export U22_STAGE_DIR=$S/stage-u22-chat
run $PY -u $A/u22_chat_tests.py > $S/out/u22_chat_$TAG.log 2>&1
echo "u22 chat exit=$?"; kill_leftovers
unset U22_STAGE_DIR

echo "=== regress common ==="
run $PY -u $A/batch-p1b_batch8-15_regress_common.py . $S/stage-regress $TAG > $S/out/regress_$TAG.log 2>&1
echo "regress exit=$?"; kill_leftovers

echo "=== regress termbase ==="
run $PY -u $A/batch-p1b_batch8-15_regress_termbase.py . $S/stage-tb $TAG > $S/out/tb_$TAG.log 2>&1
echo "tb exit=$?"; kill_leftovers

echo "=== e2e (fake endpoint, 5 сценариев) ==="
run $PY -u $A/batch-p1b_batch9-3_probe_llm_e2e.py . $S/iso-e2e $TAG > $S/out/e2e_$TAG.log 2>&1
echo "e2e exit=$?"; kill_leftovers

echo "=== u23 Part 1 (checkbox/radio theme marks) ==="
rm -rf $S/stage-u23-p1
run $PY -u $A/u23_p1_checkbox_tests.py $S/stage-u23-p1 > $S/out/u23_p1_$TAG.log 2>&1
echo "u23 p1 exit=$?"; kill_leftovers

echo "=== u23 Part 3 (chat geometry on resize) ==="
rm -rf $S/stage-u23-p3
run $PY -u $A/u23_p3_chat_tests.py $S/stage-u23-p3 > $S/out/u23_p3_$TAG.log 2>&1
echo "u23 p3 exit=$?"; kill_leftovers

echo "=== u23 Parts 2+4 (real window: layout + profile label) ==="
rm -rf $S/stage-u23-p24
run $PY -u $A/u23_p24_app_tests.py $S/stage-u23-p24 > $S/out/u23_p24_$TAG.log 2>&1
echo "u23 p24 exit=$?"; kill_leftovers

echo "=== u23 static audit ==="
run $PY -u $A/u23_static.py > $S/out/u23_static_$TAG.log 2>&1
echo "u23 static exit=$?"

echo "=== SUITE VERDICTS ==="
grep -h "RESULT\|passed\|SUMMARY\|TOTAL" $S/out/c1_$TAG.log $S/out/c2_$TAG.log $S/out/c3_$TAG.log \
     $S/out/c11_$TAG.log $S/out/i1_$TAG.log $S/out/i2_$TAG.log \
     $S/out/tbl1_$TAG.log $S/out/tbl12_$TAG.log $S/out/charact_$TAG.log \
     $S/out/tm1_suite_$TAG.log $S/out/tm1_1_suite_$TAG.log \
     $S/out/tm2_suite_$TAG.log $S/out/tm3_suite_$TAG.log $S/out/tm31_suite_$TAG.log \
     $S/out/tm4_suite_$TAG.log $S/out/tm5_suite_$TAG.log $S/out/tm6_suite_$TAG.log \
     $S/out/tm61_suite_$TAG.log $S/out/tm70_after_$TAG.log $S/out/tm71_suite_$TAG.log \
     $S/out/tm72_suite_$TAG.log $S/out/tm73_suite_$TAG.log $S/out/tm74_suite_$TAG.log \
     $S/out/tm741_suite_$TAG.log $S/out/u21_suite_$TAG.log 2>/dev/null | tail -40
for f in u23_p1 u23_p3 u23_p24 u22_pidcheck u20_sidecar u20_bom u20_prompts p21 p22 p23 p211 p212 p215 p216 u22_superlookup u22_chat; do
  echo "-- $f:"; grep -hE "== (u20|u22|p2)|SUITE U2\.2" $S/out/${f}_$TAG.log 2>/dev/null | tail -2
done
grep -h "OK\|FAIL\|PASS\|sha" $S/out/regress_$TAG.log $S/out/tb_$TAG.log 2>/dev/null | tail -12
grep -h "verdict\|aggregate\|requests" $S/out/e2e_$TAG.log 2>/dev/null | tail -6
echo "=== DONE ==="
