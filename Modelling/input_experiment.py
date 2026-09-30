# input_experiment.py - does the detector give the same answer whatever form the text arrives in?
# The same test texts are delivered as: plain text, chatbot-style markdown (raw vs through the
# input layer), HTML, Word, PDF and a screenshot (OCR). If the input layer works, every
# variant should score like the plain text. Raw markdown shows what happens WITHOUT it.
#
# run from the repo root (after train_models.py / sentence_model.py):
#   python "Modelling/my model/input_experiment.py"            (add --ocr-n 0 to skip OCR)

from __future__ import annotations

import argparse
import random
import re
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd

import common as C
import input_adapters as ia
from scoring import score_text, split_sentences


# ---------- turn a plain text into each input type ----------

def to_markdown(text, rng):
    # imitate chatbot formatting: title heading, one bullet per sentence without the full
    # stop, a few **bold** lead-ins; the words stay exactly the same
    sents = [s for _, _, s in split_sentences(text)]
    if len(sents) < 3:
        return text
    out = ["## " + sents[0].rstrip(".!?"), ""]
    for s in sents[1:]:
        words = s.rstrip(".!?").split()
        if len(words) > 4 and rng.random() < 0.4:
            words[0], words[2] = "**" + words[0], words[2] + "**"
        out.append("- " + " ".join(words))
    return "\n".join(out)


def to_html(text):
    return "<html><body>" + "".join(f"<p>{p}</p>" for p in text.split("\n\n")) + "</body></html>"


def to_docx(text, path):
    from docx import Document
    d = Document()
    for p in text.split("\n\n"):
        d.add_paragraph(p)
    d.save(path)


def to_pdf(text, path):
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import Paragraph, SimpleDocTemplate
    from xml.sax.saxutils import escape
    st = getSampleStyleSheet()["Normal"]
    SimpleDocTemplate(str(path), pagesize=A4).build([Paragraph(escape(p), st) for p in text.split("\n\n")])


def to_png(text, path):
    # a plain screenshot: wrapped lines, blank line between paragraphs
    import textwrap
    from PIL import Image, ImageDraw, ImageFont
    try:
        font = ImageFont.truetype("DejaVuSans.ttf", 22)
    except OSError:
        try:
            font = ImageFont.truetype("arial.ttf", 22)
        except OSError:
            font = ImageFont.load_default()
    lines = []
    for p in text.split("\n\n"):
        lines += textwrap.wrap(p, 75) + [""]
    img = Image.new("RGB", (1100, 34 * len(lines) + 40), "white")
    draw = ImageDraw.Draw(img)
    for i, line in enumerate(lines):
        draw.text((24, 20 + 34 * i), line, fill="black", font=font)
    img.save(path)


# ---------- experiment ----------

def run(texts, labels, doc_b, sent_b, ocr_n, seed=0):
    rng = random.Random(seed)
    tmp = Path(tempfile.mkdtemp())
    score = lambda t: score_text(t, doc_b, sent_b, n_boot=0)["doc_prob"]
    rows = []
    for i, (t, y) in enumerate(zip(texts, labels)):
        plain = ia.load_input(t)["text"]
        md = to_markdown(plain, rng)
        variants = {
            "plain text": plain,
            "markdown, raw (no input layer)": clean_only(md),
            "markdown -> input layer": ia.load_input(md)["text"],
            "HTML -> input layer": ia.load_input(to_html(plain))["text"],
        }
        to_docx(plain, tmp / "x.docx"); variants["Word .docx -> input layer"] = ia.load_input(tmp / "x.docx")["text"]
        to_pdf(plain, tmp / "x.pdf"); variants["PDF -> input layer"] = ia.load_input(tmp / "x.pdf")["text"]
        if i < ocr_n:
            to_png(plain, tmp / "x.png"); variants["screenshot -> OCR"] = ia.load_input(tmp / "x.png")["text"]
        p_plain = score(plain)
        for name, v in variants.items():
            p = p_plain if name == "plain text" else score(v)
            rows.append({"i": i, "label": y, "variant": name, "p_ai": p, "delta": abs(p - p_plain),
                         "same_verdict": (p >= 0.5) == (p_plain >= 0.5)})
        if (i + 1) % 50 == 0:
            print(f"  {i + 1}/{len(texts)} texts")
    return pd.DataFrame(rows)


def clean_only(text):
    # what a naive system does: the same cleaning as training, but no format handling
    import clean
    return clean.mask_pii(clean.normalise_text(text))[0]


def summarise(res):
    def agg(d):
        ai, hu = d[d.label == 1], d[d.label == 0]
        return pd.Series({
            "n": len(d),
            "ai_recall": (ai.p_ai >= 0.5).mean(),
            "human_fpr": (hu.p_ai >= 0.5).mean(),
            "mean_abs_change_vs_plain": d.delta.mean(),
            "same_verdict_as_plain": d.same_verdict.mean(),
        })
    order = list(dict.fromkeys(res["variant"]))
    return res.groupby("variant").apply(agg).reindex(order)


def fig_summary(tab, out):
    plt = C.plot_setup()
    fig, ax = plt.subplots(figsize=(7.2, 0.45 * len(tab) + 1.3))
    y = np.arange(len(tab))[::-1]
    ax.barh(y + 0.2, tab["ai_recall"], 0.4, color=C.AI, label="AI texts caught (recall)")
    ax.barh(y - 0.2, tab["human_fpr"], 0.4, color=C.HUMAN, label="Human texts flagged (false positive rate)")
    for yy, r, f in zip(y, tab["ai_recall"], tab["human_fpr"]):
        ax.text(r + 0.01, yy + 0.2, f"{r:.0%}", va="center", fontsize=7)
        ax.text(f + 0.01, yy - 0.2, f"{f:.0%}", va="center", fontsize=7)
    ax.set_yticks(y, tab.index)
    ax.set_xlim(0, 1.08)
    ax.set_title("Same texts, different input types")
    ax.legend(fontsize=7, loc="lower right")
    C.save_fig(fig, out, "fig_input_types")


def main():
    ap = argparse.ArgumentParser(description="Input-type robustness experiment.")
    ap.add_argument("--text", default="data/unified_clean.csv")
    ap.add_argument("--model", default=C.FINAL_MODEL)
    ap.add_argument("--sentence-model", default="models/sentence_model.joblib")
    ap.add_argument("--n", type=int, default=400, help="test texts (half AI, half human)")
    ap.add_argument("--ocr-n", type=int, default=60, help="how many of them also go through OCR (slow)")
    ap.add_argument("--out", default="models")
    ap.add_argument("--figures", default="figures")
    args = ap.parse_args()

    doc_b = C.load_bundle(args.model)
    sent_b = C.load_bundle(args.sentence_model) if Path(args.sentence_model).exists() else None
    df = pd.read_csv(args.text, usecols=["text", "label", "split", "dataset"])
    test = df[df.split == "test"].sample(frac=1, random_state=42)
    # balanced across source x label; interleaved so the OCR subset is balanced too
    groups = [g.head(args.n // 4) for _, g in test.groupby(["dataset", "label"])]
    sample = pd.concat(groups).sample(frac=1, random_state=1).reset_index(drop=True)
    print(f"texts: {len(sample)} | OCR subset: {min(args.ocr_n, len(sample))}")

    res = run(sample["text"].tolist(), sample["label"].tolist(), doc_b, sent_b, args.ocr_n)
    tab = summarise(res)
    out = Path(args.out); out.mkdir(parents=True, exist_ok=True)
    res.to_csv(out / "input_experiment_rows.csv", index=False)
    tab.round(4).to_csv(out / "input_experiment.csv")
    fig_summary(tab, args.figures)
    print("\n=== same texts, different input types ===")
    print(tab.round(3).to_string())


if __name__ == "__main__":
    main()
