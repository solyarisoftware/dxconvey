"""The drawing layer: four kinds of figure, built from seven small modules.

The tool's figures answer four questions, specified in
`docs/tool/figures-requirements.md`:

* ``curve`` — *how does it vary?* The axis is continuous and the value exists
  between two samples: the shape is the message.
* ``strip`` — *how much is each one?* The axis is a finite enumeration.
* ``boxes`` — *how is it built?* Nodes and connections.
* ``grid`` — *comparison*: a composition of the other kinds.

The modules have one direction of dependence:

* ``glyphs`` defines the Braille and block cell alphabets.
* ``canvas`` supplies drawing arithmetic without knowing what is drawn.
* ``curve`` draws continuous axes; ``strip`` draws finite enumerations.
* ``boxes`` draws topology; ``grid`` composes already-drawn blocks.

The instrument-specific adapters live above this layer. They supply plain data and
must not move domain knowledge into these reusable drawing primitives.
"""

from __future__ import annotations

from .glyphs import BLOCK, BRAILLE, GLYPHS

__all__ = ["BLOCK", "BRAILLE", "GLYPHS"]
