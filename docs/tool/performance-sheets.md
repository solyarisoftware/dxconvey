---
document_type: "guide"
completeness: "substantial"
completeness_scope: "Short orientation and pointer to the detailed performance sheet reference."
verification: "Local sheet composition and the detailed companion reference."
limitations: "This overview deliberately does not enumerate every field or target setting."
---

# Reading a performance sheet

**[DX7II only]** A performance sheet shows which voices play when you press a
key. A DX7 has no performance layer: use the sheet to plan how to recreate the
arrangement, not as a file to load into a DX7.

```bash
dxconvey show performance FILE
dxconvey show performance FILE --slot 3 --sheet
```

Replace `FILE` with the dump path and `3` with a **performance slot** from the
list. The voice slots on the sheet are separate references. To inspect one of
those voices, use `dxconvey show voice FILE --slot N --sheet` with its voice
slot in place of `N`, provided the dump contains that voice.

Read `LAYOUT` first:

- `single`: only A plays, even if the record stores settings for B.
- `dual`: A and B play together. Check balance, detune and note shifts.
- `split`: A plays below the split key. B plays **from the split key upwards**.

The voice assignments come from the performance record. Sound labels and timing
estimates depend on the linked voice data and are not listening results.

For the field-by-field explanation and the limits of what a dump can tell you,
see [Reading a DX7II performance sheet](performance-display.md).
