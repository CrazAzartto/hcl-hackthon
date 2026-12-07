"""Owner: Gayathri (Member 2 – Document Processing & Ingestion)."""
from app.services.chunker import MAX_CHARS, OVERLAP_CHARS, chunk_sections, split_text
from app.services.sections import DetectedSection


def test_short_section_is_one_chunk():
    sec = DetectedSection("4. Claims", "4", 3, 3, ["Claims must be submitted within 15 days."])
    chunks = chunk_sections([sec])
    assert len(chunks) == 1
    assert (chunks[0].section, chunks[0].section_number, chunks[0].page_start) == ("4. Claims", "4", 3)


def test_long_section_splits_on_sentences_with_overlap():
    sentences = [f"Rule number {i} applies to every employee on business travel." for i in range(40)]
    pieces = split_text(" ".join(sentences))
    assert len(pieces) > 1
    assert all(len(p) <= MAX_CHARS for p in pieces)
    assert all(p.endswith(".") for p in pieces)  # never cut mid-sentence
    tail = pieces[0][-OVERLAP_CHARS:]
    last_sentence = pieces[0].split(". ")[-1]
    assert last_sentence in pieces[1] or tail.split(". ")[-1] in pieces[1]


def test_single_huge_sentence_is_hard_split():
    pieces = split_text("word " * 600)
    assert all(len(p) <= MAX_CHARS for p in pieces)
