"""Susun ringkasan hasil run pipeline (Markdown) dari artefak yang dihasilkan tiap tahap."""
from __future__ import annotations

import argparse

from src.config import Paths, get_paths
from src.transformation.load_warehouse import table_counts, warehouse_has_data
from src.utils import get_logger, now_iso, read_json

log = get_logger("report")


def build_report(paths: Paths | None = None) -> str:
    paths = paths or get_paths()
    lines = ["# Ringkasan Run Pipeline Olist", "", f"Dibuat: {now_iso()}", ""]

    wm = read_json(paths.watermark_file, {}) or {}
    last = wm.get("last_loaded_month")
    lines += ["## Incremental loading", f"- Watermark (bulan terakhir dimuat): `{last}`", ""]

    if warehouse_has_data(paths):
        lines += ["## Isi warehouse (DuckDB)", "", "| Tabel | Baris |", "|---|---|"]
        lines += [f"| {t} | {n:,} |" for t, n in table_counts(paths).items()]
        lines.append("")

    val = read_json(paths.staging / "_validation_summary.json", {}) or {}
    if val.get("per_table"):
        lines += ["## Validasi kontrak data (run terakhir)", "",
                  "| Tabel | Total | Ditolak | Rasio |", "|---|---|---|---|"]
        for t, v in val["per_table"].items():
            lines.append(f"| {t} | {v['total']:,} | {v['rejected']:,} | {v['ratio']:.2%} |")
        lines += ["", f"Ambang gagal: {val.get('threshold'):.0%}", ""]

    cl = read_json(paths.clean / "_cleaning_report.json", {}) or {}
    if cl.get("totals"):
        lines += ["## Dampak cleaning (kumulatif)", ""]
        lines += [f"- {k}: {v:,}" for k, v in cl["totals"].items()]
        if cl.get("outlier_bounds"):
            lines.append(f"- batas outlier harga (IQR): `{cl['outlier_bounds']}`")
        lines.append("")

    mm = read_json(paths.reports / "model_metrics.json", {}) or {}
    if mm:
        lines += ["## Model prediksi keterlambatan", "",
                  f"Model terbaik: **{mm['best_model']}**  |  data: {mm['dataset']}", "",
                  "| Model | Precision | Recall | F1 | ROC-AUC | PR-AUC |", "|---|---|---|---|---|---|"]
        for name, m in mm["models"].items():
            def f(x):
                return "-" if x is None else f"{x:.3f}"
            lines.append(f"| {name} | {f(m['precision'])} | {f(m['recall'])} | {f(m['f1'])} | "
                         f"{f(m['roc_auc'])} | {f(m['pr_auc'])} |")
        lines.append("")

    eda = read_json(paths.reports / "eda_summary.json", {}) or {}
    if eda:
        lines += ["## EDA", f"- Pesanan dengan info pengiriman: {eda['orders_with_delivery_info']:,}",
                  f"- Pesanan terlambat: {eda['late_orders']:,} ({(eda['late_rate'] or 0):.2%})",
                  "- Grafik: " + ", ".join(f"`reports/figures/{n}`" for n in eda["figures"]), ""]
    return "\n".join(lines)


def run(paths: Paths | None = None):
    paths = paths or get_paths()
    paths.reports.mkdir(parents=True, exist_ok=True)
    out = paths.reports / "pipeline_run_summary.md"
    out.write_text(build_report(paths), encoding="utf-8")
    log.info("laporan ringkas -> %s", out)
    return out


def main() -> None:
    argparse.ArgumentParser(description="Ringkasan run pipeline").parse_args()
    print(run())


if __name__ == "__main__":
    main()
