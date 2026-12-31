"""The text the tool prints: how wide it is, and how a number agrees with its noun.

A report is read in a terminal and in a diff, and it is also copied into the
documents, so its width is a decision and not an accident.  There is one number
for prose — the brief, the verbose tables, the blocks of `--details`,
the reference sheets — and the drawings keep their own geometry (the operator
table, the algorithm boxes, the envelope figures and the keyboard bars are
composed for the sheet, and they are pictures, not paragraphs).

The rule, in one sentence: a line the tool breaks keeps its columns, because the
break is where the tool decides; a line left long is broken by the terminal, at
an arbitrary column, and the columns of the table around it are lost.
"""

#: The width of everything printed as prose.  100 is the width the densest report
#: already needed (`show performance` names two voices with their algorithms on
#: one row), so the number is the one measured, not the one inherited from 80.
REPORT_WIDTH = 100


def plural(count: int, singular: str, plural_form: str | None = None) -> str:
    """``1 voice``, ``2 voices`` — the number and its noun, agreeing.

    The report used to write ``2 voice(s)``: a parenthesis that asks the reader to
    do the grammar, in the one place where the number is already known.  Every line
    of the tool says ``2 voices`` (or ``1 voice``) now.
    """
    if count == 1:
        return f"{count} {singular}"
    return f"{count} {plural_form or singular + 's'}"
