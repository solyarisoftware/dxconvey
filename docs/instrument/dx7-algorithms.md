---
document_type: "reference"
completeness: "substantial"
completeness_scope: "All 32 routings, with programming notes."
verification: "Generated from routing declarations; topology and output have regression tests."
limitations: "Timbre descriptions are guidance, not measured acoustic equivalence."
---

# The 32 DX7 algorithms — routing, diagrams and what they sound like

**[both]** An **algorithm** connects six operators. Follow the diagram to
see which operators you hear directly and which shape the sound of others.
The routing survives DX7II-to-DX7 conversion; the sound can still change.

The panel and `dxconvey` number the algorithms **1–32**. The packed voice
stores **0–31** in the low five bits at offset 110, not in the DX7II
supplement. For example, stored value 0 selects algorithm 1.

**The factory voices named in these notes are the 32 of Yamaha's DX7 ROM1A cartridge; the DX7II's VRC banks reuse several of those names with other contents.**

---

## What Yamaha says about the diagrams

The following four passages come from the
[DX7 Operating Manual](https://usa.yamaha.com/support/manuals/index.html?c=music_production&k=dx7&l=en)
(text edition; see Appendix C for links):

> The DX7 has 32 different pre-programmed algorithms. The 32 algorithms are
> displayed graphically along the top of the control panel above the selector
> keys. Taking algorithm number one as an example, the lowest two operators
> - 1 and 3 - are carriers. The four operators above the carriers will
> function as modulators. The output of operator 6 is fed back (feedback) to
> its input. — *FM Tone Generation, 3. Algorithms*

That single paragraph fixes the layout of every diagram below (carriers at the
bottom, modulators above) **and** the routing of algorithm 1, which is why
algorithm 1 is the manual's own worked example and the first entry here.

> When the operator is used as a carrier the envelope data determines the
> volume envelope of the note produced. When the operator is used as a
> modulator the envelope data determines the timbre envelope of the note
> produced. — *FM Tone Generation in the DX7, 3) Envelope Data*

> One operator in each of the 32 algorithms has its output fed back to its
> input. This is the feedback operator. The amount of feedback applied can be
> adjusted over a range of 0 to 7. By increasing the FEEDBACK level the
> harmonics are increased, resulting in the generation of noise-like sounds.
> — *Edit Mode, FEEDBACK*

> This configuration [carrier with carrier] results in a pure sine wave
> output from both operators. The combination of these waveforms can sound
> much like a conventional organ. — *Basic Operator Functions, 2) Carrier
> and Carrier*

And for the two machines: *“The basic Voice of the new DX is almost exactly
the same as that of the original DX7”* (DX7II FD/D Owner's Manual, the “New”
chapter). This describes the shared design, not a check of every routing.

Everything else in this file is FM practice (how a given depth, ratio or
envelope behaves), cross-checked against the factory voices of Yamaha's own
ROM1A cartridge: Appendix B lists the algorithm of each of those 32 voices.

---

## How to read the diagrams

Signal flows downwards, the way the chart printed on the DX7 draws it: the
operators at the bottom of a stack are the carriers, and the operators above
them modulate it.

```text
    ┌─────┐        an operator: a sine oscillator with its own envelope,
    │ OP5 │        frequency ratio, level scaling and keyboard scaling
    └──┬──┘
       │
    ┌──▼──┐        ▼  modulation input: the operator above adds its output
    │ OP1 │           to the phase of this one, i.e. it modulates it
    └──┬──┘
       │
    ┌──▼──┐
    │ OP3 │◀─╮      ◀─╮ a feedback loop: the operator's own output is fed
    └──┬──┴──╯         back into its phase, which turns the sine into
       │               something close to a sawtooth as the amount rises
       └──┬───┘
          ▼
       OUTPUT      the operator reaches the audio output: it is a carrier.
                   Carriers are the ones drawn at the bottom of a stack,
                   and the only ones whose output level acts as a volume
```

A **carrier** adds its output to the voice output; a **modulator** never
reaches the output, it only perturbs the phase of the operator below it.
These are typical effects, not predictions for every patch:

| parameter | on a carrier | on a modulator |
| --- | --- | --- |
| output level (OL) | the volume of that component | how much modulation is applied → the brightness |
| envelope | the amplitude envelope you hear | how the brightness changes over time |
| ratio / detune | the pitch of an audible partial | the position of the sidebands it creates |
| feedback | can enrich the carrier's spectrum | can change the spectrum driving the next operator |
| velocity / key scaling | louder or quieter notes | brighter or duller notes |

Where two or three operators feed the same target, the diagram shows a rail
that joins them before they enter: the DX7 adds those modulation amounts
(the OPS chip accumulates them on a modulation bus). That is why algorithms
7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 20, 26, 27 have multiple inputs to one operator.
The target can itself be a modulator: in algorithm 14, OP5 and OP6
feed OP4, which feeds OP3. The opposite pattern, a shared modulator,
occurs in 19, 20, 21, 22, 23, 24, 25. Algorithm 20 has both patterns.

## The four building blocks

All 32 algorithms are combinations of four shapes (the same vocabulary the
DX7 literature uses for them):

| block | shape | what it gives | algorithms |
| --- | --- | --- | --- |
| **stacked** | one or more modulators in series, ending on one carrier | each extra operator adds a layer of sidebands: the deeper the stack, the more the timbre depends on several envelopes | 1, 3 (four and three deep) |
| **branch** | two or more modulators summed onto one operator | several envelopes can shape the same modulation input | 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 20, 26, 27 |
| **root** | one modulator driving two or more carriers | several carriers that move together in timbre, so they can be detuned against each other without breaking apart | 19, 20, 21, 22, 23, 24, 25 |
| **carrier only** | a carrier with no other operator feeding it | a sine component unless self-feedback changes its spectrum | 23, 24, 25, 26, 27, 28, 29, 30, 31, 32 (algorithm 32 is six of them) |

Only one operator per algorithm can carry the feedback, and only in
algorithms 4 and 6 is the feedback returned to a *different* operator (the
carrier of the stack back into its own top modulator).

## The algorithms at a glance

| # | carriers | modulators | feedback | formula |
| --- | --- | --- | --- | --- |
| **1** | OP1 OP3 | OP2 → OP1 · OP4 → OP3 · OP5 → OP4 · OP6 → OP5 | OP6 on itself | `OP2 → OP1  ;  OP6 → OP5 → OP4 → OP3` |
| **2** | OP1 OP3 | OP2 → OP1 · OP4 → OP3 · OP5 → OP4 · OP6 → OP5 | OP2 on itself | `OP2 → OP1  ;  OP6 → OP5 → OP4 → OP3` |
| **3** | OP1 OP4 | OP2 → OP1 · OP3 → OP2 · OP5 → OP4 · OP6 → OP5 | OP6 on itself | `OP3 → OP2 → OP1  ;  OP6 → OP5 → OP4` |
| **4** | OP1 OP4 | OP2 → OP1 · OP3 → OP2 · OP5 → OP4 · OP6 → OP5 | OP4 → OP6 (top modulator of the stack) | `OP3 → OP2 → OP1  ;  OP6 → OP5 → OP4` |
| **5** | OP1 OP3 OP5 | OP2 → OP1 · OP4 → OP3 · OP6 → OP5 | OP6 on itself | `OP2 → OP1  ;  OP4 → OP3  ;  OP6 → OP5` |
| **6** | OP1 OP3 OP5 | OP2 → OP1 · OP4 → OP3 · OP6 → OP5 | OP5 → OP6 (top modulator of the stack) | `OP2 → OP1  ;  OP4 → OP3  ;  OP6 → OP5` |
| **7** | OP1 OP3 | OP2 → OP1 · OP5 + OP4 → OP3 · OP6 → OP5 | OP6 on itself | `OP2 → OP1  ;  (OP6 → OP5) + OP4 → OP3` |
| **8** | OP1 OP3 | OP2 → OP1 · OP5 + OP4 → OP3 · OP6 → OP5 | OP4 on itself | `OP2 → OP1  ;  (OP6 → OP5) + OP4 → OP3` |
| **9** | OP1 OP3 | OP2 → OP1 · OP5 + OP4 → OP3 · OP6 → OP5 | OP2 on itself | `OP2 → OP1  ;  (OP6 → OP5) + OP4 → OP3` |
| **10** | OP1 OP4 | OP2 → OP1 · OP3 → OP2 · OP6 + OP5 → OP4 | OP3 on itself | `OP3 → OP2 → OP1  ;  OP6 + OP5 → OP4` |
| **11** | OP1 OP4 | OP2 → OP1 · OP3 → OP2 · OP6 + OP5 → OP4 | OP6 on itself | `OP3 → OP2 → OP1  ;  OP6 + OP5 → OP4` |
| **12** | OP1 OP3 | OP2 → OP1 · OP6 + OP5 + OP4 → OP3 | OP2 on itself | `OP2 → OP1  ;  OP6 + OP5 + OP4 → OP3` |
| **13** | OP1 OP3 | OP2 → OP1 · OP6 + OP5 + OP4 → OP3 | OP6 on itself | `OP2 → OP1  ;  OP6 + OP5 + OP4 → OP3` |
| **14** | OP1 OP3 | OP2 → OP1 · OP4 → OP3 · OP6 + OP5 → OP4 | OP6 on itself | `OP2 → OP1  ;  OP6 + OP5 → OP4 → OP3` |
| **15** | OP1 OP3 | OP2 → OP1 · OP4 → OP3 · OP6 + OP5 → OP4 | OP2 on itself | `OP2 → OP1  ;  OP6 + OP5 → OP4 → OP3` |
| **16** | OP1 | OP5 + OP3 + OP2 → OP1 · OP4 → OP3 · OP6 → OP5 | OP6 on itself | `(OP6 → OP5) + (OP4 → OP3) + OP2 → OP1` |
| **17** | OP1 | OP5 + OP3 + OP2 → OP1 · OP4 → OP3 · OP6 → OP5 | OP2 on itself | `(OP6 → OP5) + (OP4 → OP3) + OP2 → OP1` |
| **18** | OP1 | OP4 + OP3 + OP2 → OP1 · OP5 → OP4 · OP6 → OP5 | OP3 on itself | `(OP6 → OP5 → OP4) + OP3 + OP2 → OP1` |
| **19** | OP1 OP4 OP5 | OP2 → OP1 · OP3 → OP2 · OP6 → OP4 · OP6 → OP5 | OP6 on itself | `OP3 → OP2 → OP1  ;  OP6 → OP4  ;  OP6 → OP5` |
| **20** | OP1 OP2 OP4 | OP3 → OP1 · OP3 → OP2 · OP6 + OP5 → OP4 | OP3 on itself | `OP3 → OP1  ;  OP3 → OP2  ;  OP6 + OP5 → OP4` |
| **21** | OP1 OP2 OP4 OP5 | OP3 → OP1 · OP3 → OP2 · OP6 → OP4 · OP6 → OP5 | OP3 on itself | `OP3 → OP1  ;  OP3 → OP2  ;  OP6 → OP4  ;  OP6 → OP5` |
| **22** | OP1 OP3 OP4 OP5 | OP2 → OP1 · OP6 → OP3 · OP6 → OP4 · OP6 → OP5 | OP6 on itself | `OP2 → OP1  ;  OP6 → OP3  ;  OP6 → OP4  ;  OP6 → OP5` |
| **23** | OP1 OP2 OP4 OP5 | OP3 → OP2 · OP6 → OP4 · OP6 → OP5 | OP6 on itself | `OP1  ;  OP3 → OP2  ;  OP6 → OP4  ;  OP6 → OP5` |
| **24** | OP1 OP2 OP3 OP4 OP5 | OP6 → OP3 · OP6 → OP4 · OP6 → OP5 | OP6 on itself | `OP1  ;  OP2  ;  OP6 → OP3  ;  OP6 → OP4  ;  OP6 → OP5` |
| **25** | OP1 OP2 OP3 OP4 OP5 | OP6 → OP4 · OP6 → OP5 | OP6 on itself | `OP1  ;  OP2  ;  OP3  ;  OP6 → OP4  ;  OP6 → OP5` |
| **26** | OP1 OP2 OP4 | OP3 → OP2 · OP6 + OP5 → OP4 | OP6 on itself | `OP1  ;  OP3 → OP2  ;  OP6 + OP5 → OP4` |
| **27** | OP1 OP2 OP4 | OP3 → OP2 · OP6 + OP5 → OP4 | OP3 on itself | `OP1  ;  OP3 → OP2  ;  OP6 + OP5 → OP4` |
| **28** | OP1 OP3 OP6 | OP2 → OP1 · OP4 → OP3 · OP5 → OP4 | OP5 on itself | `OP2 → OP1  ;  OP5 → OP4 → OP3  ;  OP6` |
| **29** | OP1 OP2 OP3 OP5 | OP4 → OP3 · OP6 → OP5 | OP6 on itself | `OP1  ;  OP2  ;  OP4 → OP3  ;  OP6 → OP5` |
| **30** | OP1 OP2 OP3 OP6 | OP4 → OP3 · OP5 → OP4 | OP5 on itself | `OP1  ;  OP2  ;  OP5 → OP4 → OP3  ;  OP6` |
| **31** | OP1 OP2 OP3 OP4 OP5 | OP6 → OP5 | OP6 on itself | `OP1  ;  OP2  ;  OP3  ;  OP4  ;  OP6 → OP5` |
| **32** | OP1 OP2 OP3 OP4 OP5 OP6 | none: all six operators are carriers | OP6 on itself | `OP1  ;  OP2  ;  OP3  ;  OP4  ;  OP5  ;  OP6` |



## The algorithms, one by one

### Algorithm 1 · a 4-operator chain and a 2-operator pair

| | |
| --- | --- |
| **carriers** | OP1 OP3 (2 of 6 operators reach the output) |
| **modulators** | OP2 → OP1 · OP4 → OP3 · OP5 → OP4 · OP6 → OP5 |
| **feedback** | OP6 on itself |
| **formula** | `OP2 → OP1  ;  OP6 → OP5 → OP4 → OP3` |
| **structure** | stack of 2: OP2 → OP1  ;  stack of 4: OP6 → OP5 → OP4 → OP3 |
| **factory ROM1A voices** | none of the 32 voices of Yamaha's original voice ROM uses this algorithm |


```text
         ┌─────┐
         │ OP6 │◀─╮
         └──┬──┴──╯
            │
         ┌──▼──┐
         │ OP5 │
         └──┬──┘
            │
┌─────┐  ┌──▼──┐
│ OP2 │  │ OP4 │
└──┬──┘  └──┬──┘
   │        │
┌──▼──┐  ┌──▼──┐
│ OP1 │  │ OP3 │
└──┬──┘  └──┬──┘
   └───┬────┘
       ▼
    OUTPUT
```

**How it sounds.** Two stacks side by side, and the shape every FM tutorial draws first. The deep stack OP6→OP5→OP4→OP3 builds its spectrum in three modulation steps, so it can go from a soft sine to a clangorous, bell-like tone by raising three output levels; OP2→OP1 is a plain pair that stays bright and simple. Because there are two carriers there are two independent amplitude envelopes: one component for the body and one for the attack or for a second partial is the classic use, and the feedback on OP6 colours every stage of the deep chain at once.

**Typical sounds**

- electric piano and tine sounds: a short bright pair for the attack, the deep chain for the body
- bells, marimba, glockenspiel, celesta
- plucked and struck basses, guitar-like attacks
- sounds that need one component to decay much faster than the other

**Programming it.** OP1 and OP3 are the two volumes, and their envelopes are the two parts of the sound. Bring the pair in first (OP2 high, OP1 low, fast decay), then add the deep chain: OP4 is the first modulation step (the general brightness of OP3), OP5 the second (roughness and extra sidebands), OP6 the third (the highest harmonics). Feedback on OP6 is the fastest way to a saw-like edge, and it is worth using the velocity and keyboard scaling of OP5/OP6 to make that edge appear only on hard playing.

*Algorithm 2 has the same routing with the feedback moved from the head of the deep chain to the head of the pair. The factory INIT voice is this algorithm with only OP1 audible (output level 99, every other operator at 0), which is why an unprogrammed slot plays a pure sine. Nobody at Yamaha used it in the ROM1A cartridge: the manual's own worked example is not one of the 32 factory voices.*

**Operator by operator**

| op | role | modulates | modulated by | its output level |
| --- | --- | --- | --- | --- |
| OP6 | modulator (depth 3) | OP5 | — (feedback on itself) | sets how much this operator modulates OP5 → the brightness of that stage |
| OP5 | modulator (depth 2) | OP4 | OP6 | sets how much this operator modulates OP4 → the brightness of that stage |
| OP4 | modulator (depth 1) | OP3 | OP5 | sets how much this operator modulates OP3 → the brightness of that stage |
| OP3 | carrier | — | OP4 | sets the volume of this component |
| OP2 | modulator (depth 1) | OP1 | — | sets how much this operator modulates OP1 → the brightness of that stage |
| OP1 | carrier | — | OP2 | sets the volume of this component |

**If the voice comes from a DX7II.** The algorithm itself is identical on a DX7 and on a DX7II: the routing is not part of the 35 bytes of the AMEM supplement, so it converts unchanged. What a DX7II → DX7 move can change is what the operators are asked to do with the DX7II-only parameters (`docs/tool/dx7ii-to-dx7-conversion.md`). Routing and stored feedback amount survive. Fractional scaling and AMS can affect carriers or modulators: carrier levels shape volume, modulator levels shape timbre. The actual supplement decides which settings need adaptation; stack depth is not a fidelity measure.

### Algorithm 2 · algorithm 1 with the feedback on the short stack

| | |
| --- | --- |
| **carriers** | OP1 OP3 (2 of 6 operators reach the output) |
| **modulators** | OP2 → OP1 · OP4 → OP3 · OP5 → OP4 · OP6 → OP5 |
| **feedback** | OP2 on itself |
| **formula** | `OP2 → OP1  ;  OP6 → OP5 → OP4 → OP3` |
| **structure** | stack of 2: OP2 → OP1  ;  stack of 4: OP6 → OP5 → OP4 → OP3 |
| **factory ROM1A voices** | STRINGS 1, STRINGS 2, ORCHESTRA, KOTO — 4 of the 32 voices of Yamaha's original voice ROM (Appendix B) |


```text
            ┌─────┐
            │ OP6 │
            └──┬──┘
               │
            ┌──▼──┐
            │ OP5 │
            └──┬──┘
               │
┌─────┐     ┌──▼──┐
│ OP2 │◀─╮  │ OP4 │
└──┬──┴──╯  └──┬──┘
   │           │
┌──▼──┐     ┌──▼──┐
│ OP1 │     │ OP3 │
└──┬──┘     └──┬──┘
   └─────┬─────┘
         ▼
      OUTPUT
```

**How it sounds.** The same two stacks as algorithm 1, but the feedback wraps OP2, the modulator of the small pair. The deep chain stays clean and sine-like while the pair becomes the buzzy, saw-like part of the sound. That inversion is what the DX7 factory presets use for sounds where the attack or a secondary layer has to be dirty while the body stays pure.

**Typical sounds**

- string ensembles and orchestras: the factory STRINGS 1, STRINGS 2 and ORCHESTRA are this algorithm, a clean four-operator chain plus a saw-like pair
- electric piano with a noisy tine attack and a clean body
- woodwinds and reeds where one component has an edge
- bass sounds with a click and a round sustain

**Programming it.** As algorithm 1, but the 'edge' control is OP2's feedback: with OP1's envelope short you get a click, with a long envelope a continuous buzz. OP2's output level sets how much of that buzz reaches the output.

*One-line difference from algorithm 1: the same routing, feedback on OP2.*

**Operator by operator**

| op | role | modulates | modulated by | its output level |
| --- | --- | --- | --- | --- |
| OP6 | modulator (depth 3) | OP5 | — | sets how much this operator modulates OP5 → the brightness of that stage |
| OP5 | modulator (depth 2) | OP4 | OP6 | sets how much this operator modulates OP4 → the brightness of that stage |
| OP4 | modulator (depth 1) | OP3 | OP5 | sets how much this operator modulates OP3 → the brightness of that stage |
| OP3 | carrier | — | OP4 | sets the volume of this component |
| OP2 | modulator (depth 1) | OP1 | — (feedback on itself) | sets how much this operator modulates OP1 → the brightness of that stage |
| OP1 | carrier | — | OP2 | sets the volume of this component |

**If the voice comes from a DX7II.** The algorithm itself is identical on a DX7 and on a DX7II: the routing is not part of the 35 bytes of the AMEM supplement, so it converts unchanged. What a DX7II → DX7 move can change is what the operators are asked to do with the DX7II-only parameters (`docs/tool/dx7ii-to-dx7-conversion.md`). A voice built on the noisy pair loses its character first if OP2 is converted with a different feedback amount or a different level range; the three modulation steps of the deep chain are far more forgiving.

### Algorithm 3 · two 3-operator stacks

| | |
| --- | --- |
| **carriers** | OP1 OP4 (2 of 6 operators reach the output) |
| **modulators** | OP2 → OP1 · OP3 → OP2 · OP5 → OP4 · OP6 → OP5 |
| **feedback** | OP6 on itself |
| **formula** | `OP3 → OP2 → OP1  ;  OP6 → OP5 → OP4` |
| **structure** | 2 stacks of 3: OP3 → OP2 → OP1, OP6 → OP5 → OP4 |
| **factory ROM1A voices** | PIANO 3, CLAV 1 — 2 of the 32 voices of Yamaha's original voice ROM (Appendix B) |


```text
┌─────┐  ┌─────┐
│ OP3 │  │ OP6 │◀─╮
└──┬──┘  └──┬──┴──╯
   │        │
┌──▼──┐  ┌──▼──┐
│ OP2 │  │ OP5 │
└──┬──┘  └──┬──┘
   │        │
┌──▼──┐  ┌──▼──┐
│ OP1 │  │ OP4 │
└──┬──┘  └──┬──┘
   └───┬────┘
       ▼
    OUTPUT
```

**How it sounds.** Two identical three-operator stacks, OP6→OP5→OP4 and OP3→OP2→OP1. Each carrier gets one modulation step and each modulation step gets its own modulator, which is the most controllable configuration of the DX7: one operator for the basic timbre, one for the roughness, one for the high end. Two carriers mean two independent envelopes, and with the feedback on OP6 only the right stack has the extra edge unless you balance them deliberately. It is a strong all-round algorithm: organ, brass, string and pad patches all live here.

**Typical sounds**

- organs and drawbar-like registrations (two stacks = two ranks)
- brass and string ensembles, where the two envelopes are slightly detuned or delayed
- clavinet, harpsichord, plucked strings: the factory CLAV 1 and PIANO 3 use this algorithm

**Programming it.** OP1/OP4 set the levels of the two ranks. OP2 and OP5 are the first modulation step of each (the main timbre), OP3 and OP6 the second (the edge); to keep the two stacks matched, copy the OP2/OP5 and OP3/OP6 settings, then break the symmetry on purpose for a livelier sound.

*The two stacks can be detuned against each other with OP4/OP1 fine tuning, which is how the DX7 gets chorus-like thickness without a second voice.*

**Operator by operator**

| op | role | modulates | modulated by | its output level |
| --- | --- | --- | --- | --- |
| OP6 | modulator (depth 2) | OP5 | — (feedback on itself) | sets how much this operator modulates OP5 → the brightness of that stage |
| OP5 | modulator (depth 1) | OP4 | OP6 | sets how much this operator modulates OP4 → the brightness of that stage |
| OP4 | carrier | — | OP5 | sets the volume of this component |
| OP3 | modulator (depth 2) | OP2 | — | sets how much this operator modulates OP2 → the brightness of that stage |
| OP2 | modulator (depth 1) | OP1 | OP3 | sets how much this operator modulates OP1 → the brightness of that stage |
| OP1 | carrier | — | OP2 | sets the volume of this component |

**If the voice comes from a DX7II.** The algorithm itself is identical on a DX7 and on a DX7II: the routing is not part of the 35 bytes of the AMEM supplement, so it converts unchanged. What a DX7II → DX7 move can change is what the operators are asked to do with the DX7II-only parameters (`docs/tool/dx7ii-to-dx7-conversion.md`). Symmetric pairs of operators (OP2/OP5 and OP3/OP6) are where fractional key scaling is most visible: if only one of the two was scaled on the DX7II, the stack symmetry breaks on a DX7. AMS on OP2/OP3/OP5/OP6 is remapped 0-7 → 0-3.

### Algorithm 4 · two 3-operator stacks, feedback across the stack

| | |
| --- | --- |
| **carriers** | OP1 OP4 (2 of 6 operators reach the output) |
| **modulators** | OP2 → OP1 · OP3 → OP2 · OP5 → OP4 · OP6 → OP5 |
| **feedback** | OP4 → OP6 (top modulator of the stack) |
| **formula** | `OP3 → OP2 → OP1  ;  OP6 → OP5 → OP4` |
| **structure** | 2 stacks of 3: OP3 → OP2 → OP1, OP6 → OP5 → OP4 |
| **factory ROM1A voices** | none of the 32 voices of Yamaha's original voice ROM uses this algorithm |


```text
┌─────┐  ┌─────┐
│ OP3 │  │ OP6 │◀─╮
└──┬──┘  └──┬──┘  │
   │        │     │
┌──▼──┐  ┌──▼──┐  │
│ OP2 │  │ OP5 │  │
└──┬──┘  └──┬──┘  │
   │        │     │
┌──▼──┐  ┌──▼──┐  │
│ OP1 │  │ OP4 ├──╯
└──┬──┘  └──┬──┘
   └───┬────┘
       ▼
    OUTPUT
```

**How it sounds.** Routing of algorithm 3, feedback of neither stack's head but the carrier of the second stack: OP4's output is returned to OP6, two operators further up. The loop therefore mixes a full modulation step back into the top of the chain, which produces a harder, more metallic and less predictable spectrum than a self loop: the manual lists algorithms 4 and 6 as the two exceptions where feedback is not wrapped around a single operator. Percussive and mechanical timbres are its natural home.

**Typical sounds**

- metallic and mechanical percussion: cowbell, woodblock, gong attacks
- electric piano and clavi with a rattling edge
- aggressive brass and 'screaming' lead sounds

**Programming it.** Keep the feedback low and use it as a texture control, not as a level: at high values the loop dominates and the pitch content becomes noisy. OP6's envelope now shapes when the loop is active, so a short OP6 envelope gives the metallic part only to the attack.

*Three-operator feedback loop (OP4 → OP6 → OP5 → OP4). Dexed's Mk I engine returns OP4 to OP6; its generic and OPL engines use self-feedback on OP6.*

**Operator by operator**

| op | role | modulates | modulated by | its output level |
| --- | --- | --- | --- | --- |
| OP6 | modulator (depth 2) | OP5 | — (feedback from OP4) | sets how much this operator modulates OP5 → the brightness of that stage |
| OP5 | modulator (depth 1) | OP4 | OP6 | sets how much this operator modulates OP4 → the brightness of that stage |
| OP4 | carrier | — | OP5 | sets the volume of this component |
| OP3 | modulator (depth 2) | OP2 | — | sets how much this operator modulates OP2 → the brightness of that stage |
| OP2 | modulator (depth 1) | OP1 | OP3 | sets how much this operator modulates OP1 → the brightness of that stage |
| OP1 | carrier | — | OP2 | sets the volume of this component |

**If the voice comes from a DX7II.** The algorithm itself is identical on a DX7 and on a DX7II: the routing is not part of the 35 bytes of the AMEM supplement, so it converts unchanged. What a DX7II → DX7 move can change is what the operators are asked to do with the DX7II-only parameters (`docs/tool/dx7ii-to-dx7-conversion.md`). Note the loop when checking a converted voice: the DX7II stores one feedback amount for the algorithm, and a converter that wraps it around OP4 instead of returning it to OP6 changes the timbre of the whole second stack.

### Algorithm 5 · three 2-operator pairs

| | |
| --- | --- |
| **carriers** | OP1 OP3 OP5 (3 of 6 operators reach the output) |
| **modulators** | OP2 → OP1 · OP4 → OP3 · OP6 → OP5 |
| **feedback** | OP6 on itself |
| **formula** | `OP2 → OP1  ;  OP4 → OP3  ;  OP6 → OP5` |
| **structure** | 3 stacks of 2: OP2 → OP1, OP4 → OP3, OP6 → OP5 |
| **factory ROM1A voices** | E.PIANO 1, HARPSICH 1, ORCH-CHIME, TUB BELLS, TRAIN — 5 of the 32 voices of Yamaha's original voice ROM (Appendix B) |


```text
┌─────┐  ┌─────┐  ┌─────┐
│ OP2 │  │ OP4 │  │ OP6 │◀─╮
└──┬──┘  └──┬──┘  └──┬──┴──╯
   │        │        │
┌──▼──┐  ┌──▼──┐  ┌──▼──┐
│ OP1 │  │ OP3 │  │ OP5 │
└──┬──┘  └──┬──┘  └──┬──┘
   └────────┼────────┘
            ▼
         OUTPUT
```

**How it sounds.** Three independent pairs, each a modulator onto its own carrier. Nothing is shared, so the result is close to additive synthesis with three coloured partials: each pair can be tuned to its own ratio and given its own envelope, and the feedback on OP6 makes the third pair the 'sawtooth' one. It is the most used and the most forgiving algorithm of the DX7: almost any harmonic recipe can be built here, and one pair can be left as a pure sine for the fundamental.

**Typical sounds**

- organs and flutes with several registrations
- tubular bells, glockenspiel, celesta: the factory ORCH-CHIME and TUB BELLS use it
- electric piano: the factory E.PIANO 1 has OP2 at ratio 14.00 modulating OP1 for the tine; the other operators are at 1.00
- two- and three-part additive pads, choirs

**Programming it.** Set the pairs to harmonic ratios of the fundamental (1, 2, 3, 4, 6, 8) and shape them with their own envelopes; OP2, OP4, OP6 control the brightness of their own pair only. Feedback on OP6 turns that pair into a near-sawtooth, which is the fastest route to a rich 'analogue' sound on the DX7.

*The DX9 (4 operators) borrowed this one as its algorithm 5.*

**Operator by operator**

| op | role | modulates | modulated by | its output level |
| --- | --- | --- | --- | --- |
| OP6 | modulator (depth 1) | OP5 | — (feedback on itself) | sets how much this operator modulates OP5 → the brightness of that stage |
| OP5 | carrier | — | OP6 | sets the volume of this component |
| OP4 | modulator (depth 1) | OP3 | — | sets how much this operator modulates OP3 → the brightness of that stage |
| OP3 | carrier | — | OP4 | sets the volume of this component |
| OP2 | modulator (depth 1) | OP1 | — | sets how much this operator modulates OP1 → the brightness of that stage |
| OP1 | carrier | — | OP2 | sets the volume of this component |

**If the voice comes from a DX7II.** The algorithm itself is identical on a DX7 and on a DX7II: the routing is not part of the 35 bytes of the AMEM supplement, so it converts unchanged. What a DX7II → DX7 move can change is what the operators are asked to do with the DX7II-only parameters (`docs/tool/dx7ii-to-dx7-conversion.md`). Each pair keeps independent operator envelopes. DX7II unison detune acts between allocated copies of the whole voice, not between these carriers. Topology alone does not establish conversion fidelity.

### Algorithm 6 · three pairs, feedback across the last one

| | |
| --- | --- |
| **carriers** | OP1 OP3 OP5 (3 of 6 operators reach the output) |
| **modulators** | OP2 → OP1 · OP4 → OP3 · OP6 → OP5 |
| **feedback** | OP5 → OP6 (top modulator of the stack) |
| **formula** | `OP2 → OP1  ;  OP4 → OP3  ;  OP6 → OP5` |
| **structure** | 3 stacks of 2: OP2 → OP1, OP4 → OP3, OP6 → OP5 |
| **factory ROM1A voices** | none of the 32 voices of Yamaha's original voice ROM uses this algorithm |


```text
┌─────┐  ┌─────┐  ┌─────┐
│ OP2 │  │ OP4 │  │ OP6 │◀─╮
└──┬──┘  └──┬──┘  └──┬──┘  │
   │        │        │     │
┌──▼──┐  ┌──▼──┐  ┌──▼──┐  │
│ OP1 │  │ OP3 │  │ OP5 ├──╯
└──┬──┘  └──┬──┘  └──┬──┘
   └────────┼────────┘
            ▼
         OUTPUT
```

**How it sounds.** Algorithm 5 with the second multi-operator loop: the carrier of the third pair, OP5, is fed back into its own modulator OP6. This can give the pair a rough or metallic edge. The other pairs are outside the loop.

**Typical sounds**

- percussion: snare noise, cymbals, metal sheets, hammer noises
- bells and gongs whose upper partials must be inharmonic
- layered sounds where one pair is the 'dirt' and the others the tone

**Programming it.** Treat the third pair as a noise generator: OP6's level and the feedback amount set the density, OP5's envelope sets where the noise sits in time. Keep its carrier level modest, or it will mask the two tuned pairs. OP3/OP1 carry the pitch of the sound.

*Two-operator feedback loop (OP5 → OP6). Dexed's Mk I engine returns OP5 to OP6; its generic and OPL engines use self-feedback on OP6.*

**Operator by operator**

| op | role | modulates | modulated by | its output level |
| --- | --- | --- | --- | --- |
| OP6 | modulator (depth 1) | OP5 | — (feedback from OP5) | sets how much this operator modulates OP5 → the brightness of that stage |
| OP5 | carrier | — | OP6 | sets the volume of this component |
| OP4 | modulator (depth 1) | OP3 | — | sets how much this operator modulates OP3 → the brightness of that stage |
| OP3 | carrier | — | OP4 | sets the volume of this component |
| OP2 | modulator (depth 1) | OP1 | — | sets how much this operator modulates OP1 → the brightness of that stage |
| OP1 | carrier | — | OP2 | sets the volume of this component |

**If the voice comes from a DX7II.** The algorithm itself is identical on a DX7 and on a DX7II: the routing is not part of the 35 bytes of the AMEM supplement, so it converts unchanged. What a DX7II → DX7 move can change is what the operators are asked to do with the DX7II-only parameters (`docs/tool/dx7ii-to-dx7-conversion.md`). Feedback routing is preserved. Acoustic equivalence does not follow from that: emulator loop handling, supplements and performance data must be checked separately.

### Algorithm 7 · a pair plus two summed modulators

| | |
| --- | --- |
| **carriers** | OP1 OP3 (2 of 6 operators reach the output) |
| **modulators** | OP2 → OP1 · OP5 + OP4 → OP3 · OP6 → OP5 |
| **feedback** | OP6 on itself |
| **formula** | `OP2 → OP1  ;  (OP6 → OP5) + OP4 → OP3` |
| **structure** | stack of 2: OP2 → OP1  ;  branch of 4: (OP6 → OP5) + OP4 → OP3 |
| **factory ROM1A voices** | MARIMBA, VOICE 1 — 2 of the 32 voices of Yamaha's original voice ROM (Appendix B) |


```text
                  ┌─────┐
                  │ OP6 │◀─╮
                  └──┬──┴──╯
                     │
┌─────┐  ┌─────┐  ┌──▼──┐
│ OP2 │  │ OP4 │  │ OP5 │
└──┬──┘  └──┬──┘  └──┬──┘
   │        ├────────┘
┌──▼──┐  ┌──▼──┐
│ OP1 │  │ OP3 │
└──┬──┘  └──┬──┘
   └───┬────┘
       ▼
    OUTPUT
```

**How it sounds.** The first algorithm where two operators are summed onto the same carrier: OP6↺→OP5 and OP4 both land on OP3. In the chip this is a bus that accumulates, and the audible result is a carrier modulated by two independent sine waves — effectively two FM tones in one operator, which is how the DX7 gets a body and a metallic ring into the same note. The pair OP2→OP1 provides a second, independent component.

**Typical sounds**

- tuned percussion and plucked sounds with an inharmonic ring: the factory MARIMBA is this algorithm
- electric piano with a metallic tine on top of a warm body
- basses with a click that can be shaped separately from the sustain

**Programming it.** OP4 is the 'character' modulator and OP6→OP5 the 'ring': put them at different ratios (for instance OP4 at 1.00, OP5 at 7.00) so their sidebands interleave. Both sum into OP3, so both levels add up: lower OP4 as you raise OP5. The whole second modulator is one chain with one feedback at its head.

*First of the 'summed onto one carrier' algorithms: the chart draws two lines converging into OP3, the chip adds both modulation buses.*

**Operator by operator**

| op | role | modulates | modulated by | its output level |
| --- | --- | --- | --- | --- |
| OP6 | modulator (depth 2) | OP5 | — (feedback on itself) | sets how much this operator modulates OP5 → the brightness of that stage |
| OP5 | modulator (depth 1) | OP3 | OP6 | sets how much this operator modulates OP3 → the brightness of that stage |
| OP4 | modulator (depth 1) | OP3 | — | sets how much this operator modulates OP3 → the brightness of that stage |
| OP3 | carrier | — | OP5, OP4 | sets the volume of this component |
| OP2 | modulator (depth 1) | OP1 | — | sets how much this operator modulates OP1 → the brightness of that stage |
| OP1 | carrier | — | OP2 | sets the volume of this component |

**If the voice comes from a DX7II.** The algorithm itself is identical on a DX7 and on a DX7II: the routing is not part of the 35 bytes of the AMEM supplement, so it converts unchanged. What a DX7II → DX7 move can change is what the operators are asked to do with the DX7II-only parameters (`docs/tool/dx7ii-to-dx7-conversion.md`). AMS can affect carriers and modulators. Controller EG-bias ranges have DX7 function counterparts, shared across the instrument; the register explains recomposition and per-voice scope limitations.

### Algorithm 8 · a pair plus a summed pair, feedback on the bare modulator

| | |
| --- | --- |
| **carriers** | OP1 OP3 (2 of 6 operators reach the output) |
| **modulators** | OP2 → OP1 · OP5 + OP4 → OP3 · OP6 → OP5 |
| **feedback** | OP4 on itself |
| **formula** | `OP2 → OP1  ;  (OP6 → OP5) + OP4 → OP3` |
| **structure** | stack of 2: OP2 → OP1  ;  branch of 4: (OP6 → OP5) + OP4 → OP3 |
| **factory ROM1A voices** | GUITAR 1 — 1 of the 32 voices of Yamaha's original voice ROM (Appendix B) |


```text
                     ┌─────┐
                     │ OP6 │
                     └──┬──┘
                        │
┌─────┐  ┌─────┐     ┌──▼──┐
│ OP2 │  │ OP4 │◀─╮  │ OP5 │
└──┬──┘  └──┬──┴──╯  └──┬──┘
   │        ├───────────┘
┌──▼──┐  ┌──▼──┐
│ OP1 │  │ OP3 │
└──┬──┘  └──┬──┘
   └───┬────┘
       ▼
    OUTPUT
```

**How it sounds.** Same two-modulator sum as algorithm 7, but the feedback sits on OP4, the modulator that is not itself modulated. A self-modulating modulator is the DX7's canonical sawtooth generator, so OP4 contributes a whole harmonic series instead of a single sine, and OP6→OP5 contributes the tuned part. It is the most-used shape for solo instruments: one rich modulator for the body, one chain for the expression.

**Typical sounds**

- solo brass, saxophone and trumpet with a saw-like body
- plucked strings: the factory GUITAR 1 is this algorithm
- clarinet, oboe and reeds
- leads and 'sync-like' sounds, aggressive organs

**Programming it.** OP4 with feedback is the sound; its output level is the master brightness control of OP3. Add OP6→OP5 on top for formants, and give OP5's envelope a slow attack to make the second layer 'bloom' after the attack. OP2→OP1 remains available for a clean second component.

*Feedback on a modulator that is itself unmodulated: the most direct sawtooth in the DX7.*

**Operator by operator**

| op | role | modulates | modulated by | its output level |
| --- | --- | --- | --- | --- |
| OP6 | modulator (depth 2) | OP5 | — | sets how much this operator modulates OP5 → the brightness of that stage |
| OP5 | modulator (depth 1) | OP3 | OP6 | sets how much this operator modulates OP3 → the brightness of that stage |
| OP4 | modulator (depth 1) | OP3 | — (feedback on itself) | sets how much this operator modulates OP3 → the brightness of that stage |
| OP3 | carrier | — | OP5, OP4 | sets the volume of this component |
| OP2 | modulator (depth 1) | OP1 | — | sets how much this operator modulates OP1 → the brightness of that stage |
| OP1 | carrier | — | OP2 | sets the volume of this component |

**If the voice comes from a DX7II.** The algorithm itself is identical on a DX7 and on a DX7II: the routing is not part of the 35 bytes of the AMEM supplement, so it converts unchanged. What a DX7II → DX7 move can change is what the operators are asked to do with the DX7II-only parameters (`docs/tool/dx7ii-to-dx7-conversion.md`). Feedback amount and routing transfer. Controller ranges have separate DX7 function counterparts; they require recomposition and cannot retain DX7II per-voice scope inside a DX7 voice file.

### Algorithm 9 · a pair plus a clean summed pair, feedback on the small stack

| | |
| --- | --- |
| **carriers** | OP1 OP3 (2 of 6 operators reach the output) |
| **modulators** | OP2 → OP1 · OP5 + OP4 → OP3 · OP6 → OP5 |
| **feedback** | OP2 on itself |
| **formula** | `OP2 → OP1  ;  (OP6 → OP5) + OP4 → OP3` |
| **structure** | stack of 2: OP2 → OP1  ;  branch of 4: (OP6 → OP5) + OP4 → OP3 |
| **factory ROM1A voices** | none of the 32 voices of Yamaha's original voice ROM uses this algorithm |


```text
                     ┌─────┐
                     │ OP6 │
                     └──┬──┘
                        │
┌─────┐     ┌─────┐  ┌──▼──┐
│ OP2 │◀─╮  │ OP4 │  │ OP5 │
└──┬──┴──╯  └──┬──┘  └──┬──┘
   │           ├────────┘
┌──▼──┐     ┌──▼──┐
│ OP1 │     │ OP3 │
└──┬──┘     └──┬──┘
   └─────┬─────┘
         ▼
      OUTPUT
```

**How it sounds.** The third arrangement of the same two-modulator sum: the feedback has moved to OP2, the modulator of the small pair. OP3 is modulated by a clean OP6→OP5 chain and a clean OP4, so the main sound stays harmonic and controllable, while the second component is the bright saw-like one. It is the 'polite' member of the 7-8-9 family.

**Typical sounds**

- electric piano and organ mixtures with a bright secondary layer
- flutes and Pan flutes with breath noise
- plucked basses where the attack is dirty and the body clean

**Programming it.** Balance OP3 (the harmonic body, from OP4 and OP6→OP5) against OP1 (the buzzy component from OP2 with feedback); OP2's decay time is what makes the effect an attack or a sustain.

*Same routing as algorithms 7 and 8; the feedback placement is the difference.*

**Operator by operator**

| op | role | modulates | modulated by | its output level |
| --- | --- | --- | --- | --- |
| OP6 | modulator (depth 2) | OP5 | — | sets how much this operator modulates OP5 → the brightness of that stage |
| OP5 | modulator (depth 1) | OP3 | OP6 | sets how much this operator modulates OP3 → the brightness of that stage |
| OP4 | modulator (depth 1) | OP3 | — | sets how much this operator modulates OP3 → the brightness of that stage |
| OP3 | carrier | — | OP5, OP4 | sets the volume of this component |
| OP2 | modulator (depth 1) | OP1 | — (feedback on itself) | sets how much this operator modulates OP1 → the brightness of that stage |
| OP1 | carrier | — | OP2 | sets the volume of this component |

**If the voice comes from a DX7II.** The algorithm itself is identical on a DX7 and on a DX7II: the routing is not part of the 35 bytes of the AMEM supplement, so it converts unchanged. What a DX7II → DX7 move can change is what the operators are asked to do with the DX7II-only parameters (`docs/tool/dx7ii-to-dx7-conversion.md`). Nothing algorithm-specific is lost: the risk in a conversion is on the levels, and here they are split between a clean and a dirty component, so a small scaling error is heard as a change of balance rather than as a wrong timbre.

### Algorithm 10 · a 3-operator stack with feedback plus two summed modulators

| | |
| --- | --- |
| **carriers** | OP1 OP4 (2 of 6 operators reach the output) |
| **modulators** | OP2 → OP1 · OP3 → OP2 · OP6 + OP5 → OP4 |
| **feedback** | OP3 on itself |
| **formula** | `OP3 → OP2 → OP1  ;  OP6 + OP5 → OP4` |
| **structure** | stack of 3: OP3 → OP2 → OP1  ;  branch of 3: OP6 + OP5 → OP4 |
| **factory ROM1A voices** | TAKE OFF — 1 of the 32 voices of Yamaha's original voice ROM (Appendix B) |


```text
┌─────┐
│ OP3 │◀─╮
└──┬──┴──╯
   │
┌──▼──┐     ┌─────┐  ┌─────┐
│ OP2 │     │ OP5 │  │ OP6 │
└──┬──┘     └──┬──┘  └──┬──┘
   │           ├────────┘
┌──▼──┐     ┌──▼──┐
│ OP1 │     │ OP4 │
└──┬──┘     └──┬──┘
   └─────┬─────┘
         ▼
      OUTPUT
```

**How it sounds.** Two different ideas in one algorithm: the left stack OP3↺→OP2→OP1 is a three-operator chain whose head carries the feedback, so it behaves like a sawtooth feeding a sine feeding the output; the right carrier OP4 is modulated by both OP5 and OP6, which gives it two independent formant peaks. Strong, expressive and slightly uneven: it is a favourite for wind and brass solos because a single feedback control shapes the whole left half of the sound.

**Typical sounds**

- brass and saxophone solos, trumpet with a rip
- sound effects built from one noisy component: the factory TAKE OFF is this algorithm
- bowed strings with a reedy edge
- double reeds (oboe, bassoon) and harmonica

**Programming it.** Feedback on OP3 gives the overall 'reed' character of the first component; OP6 and OP5 then add the two formants to the second. Use different ratios for OP5 and OP6 (odd multiples work well for reeds) and let their envelopes differ so the formants move.

*OP3's feedback-shaped output modulates OP2, which modulates OP1.*

**Operator by operator**

| op | role | modulates | modulated by | its output level |
| --- | --- | --- | --- | --- |
| OP6 | modulator (depth 1) | OP4 | — | sets how much this operator modulates OP4 → the brightness of that stage |
| OP5 | modulator (depth 1) | OP4 | — | sets how much this operator modulates OP4 → the brightness of that stage |
| OP4 | carrier | — | OP6, OP5 | sets the volume of this component |
| OP3 | modulator (depth 2) | OP2 | — (feedback on itself) | sets how much this operator modulates OP2 → the brightness of that stage |
| OP2 | modulator (depth 1) | OP1 | OP3 | sets how much this operator modulates OP1 → the brightness of that stage |
| OP1 | carrier | — | OP2 | sets the volume of this component |

**If the voice comes from a DX7II.** The algorithm itself is identical on a DX7 and on a DX7II: the routing is not part of the 35 bytes of the AMEM supplement, so it converts unchanged. What a DX7II → DX7 move can change is what the operators are asked to do with the DX7II-only parameters (`docs/tool/dx7ii-to-dx7-conversion.md`). Pitch EG range is mapped by the declared factors; fractional scaling has no DX7 voice-file destination. Their audible effects depend on actual source settings, not a simple multiplier from stack depth.

### Algorithm 11 · a clean 3-operator stack plus two summed modulators

| | |
| --- | --- |
| **carriers** | OP1 OP4 (2 of 6 operators reach the output) |
| **modulators** | OP2 → OP1 · OP3 → OP2 · OP6 + OP5 → OP4 |
| **feedback** | OP6 on itself |
| **formula** | `OP3 → OP2 → OP1  ;  OP6 + OP5 → OP4` |
| **structure** | stack of 3: OP3 → OP2 → OP1  ;  branch of 3: OP6 + OP5 → OP4 |
| **factory ROM1A voices** | none of the 32 voices of Yamaha's original voice ROM uses this algorithm |


```text
┌─────┐
│ OP3 │
└──┬──┘
   │
┌──▼──┐  ┌─────┐  ┌─────┐
│ OP2 │  │ OP5 │  │ OP6 │◀─╮
└──┬──┘  └──┬──┘  └──┬──┴──╯
   │        ├────────┘
┌──▼──┐  ┌──▼──┐
│ OP1 │  │ OP4 │
└──┬──┘  └──┬──┘
   └───┬────┘
       ▼
    OUTPUT
```

**How it sounds.** Same split as algorithm 10 but the feedback is back at the head of the modulation chain for the second carrier (OP6, one of the two modulators of OP4). The left stack becomes a clean chain of sines, the right side gets the sawtooth flavour. It is the tidier of the two and works well when the two halves have to be tuned against each other.

**Typical sounds**

- brass sections and horns (rather than solos)
- clavinet, harpsichord, plucked steel strings
- layered organs with one dirty rank

**Programming it.** OP6 with feedback is the character modulator of OP4; OP5 is the second modulator of the same carrier and stays clean, which is how you keep the two formants separate. The left stack is now a textbook three-op chain: OP3 the brightness, OP2 the roughness.

**Operator by operator**

| op | role | modulates | modulated by | its output level |
| --- | --- | --- | --- | --- |
| OP6 | modulator (depth 1) | OP4 | — (feedback on itself) | sets how much this operator modulates OP4 → the brightness of that stage |
| OP5 | modulator (depth 1) | OP4 | — | sets how much this operator modulates OP4 → the brightness of that stage |
| OP4 | carrier | — | OP6, OP5 | sets the volume of this component |
| OP3 | modulator (depth 2) | OP2 | — | sets how much this operator modulates OP2 → the brightness of that stage |
| OP2 | modulator (depth 1) | OP1 | OP3 | sets how much this operator modulates OP1 → the brightness of that stage |
| OP1 | carrier | — | OP2 | sets the volume of this component |

**If the voice comes from a DX7II.** The algorithm itself is identical on a DX7 and on a DX7II: the routing is not part of the 35 bytes of the AMEM supplement, so it converts unchanged. What a DX7II → DX7 move can change is what the operators are asked to do with the DX7II-only parameters (`docs/tool/dx7ii-to-dx7-conversion.md`). The two halves of the voice use different operators, so a partial conversion (say, only the AMS remap) damages the dirty half first: check OP6's level and feedback against the original.

### Algorithm 12 · three summed modulators plus a feedback pair

| | |
| --- | --- |
| **carriers** | OP1 OP3 (2 of 6 operators reach the output) |
| **modulators** | OP2 → OP1 · OP6 + OP5 + OP4 → OP3 |
| **feedback** | OP2 on itself |
| **formula** | `OP2 → OP1  ;  OP6 + OP5 + OP4 → OP3` |
| **structure** | stack of 2: OP2 → OP1  ;  branch of 4: OP6 + OP5 + OP4 → OP3 |
| **factory ROM1A voices** | none of the 32 voices of Yamaha's original voice ROM uses this algorithm |


```text
┌─────┐     ┌─────┐  ┌─────┐  ┌─────┐
│ OP2 │◀─╮  │ OP4 │  │ OP5 │  │ OP6 │
└──┬──┴──╯  └──┬──┘  └──┬──┘  └──┬──┘
   │           ├────────┴────────┘
┌──▼──┐     ┌──▼──┐
│ OP1 │     │ OP3 │
└──┬──┘     └──┬──┘
   └─────┬─────┘
         ▼
      OUTPUT
```

**How it sounds.** OP3 is modulated by three independent operators at once (OP4, OP5 and OP6), which is the densest modulation the DX7 can apply to one carrier: the spectrum fills up quickly and can be shaped into formants, noise bands or metallic clusters. The second component is a plain pair whose modulator OP2 carries the feedback, so it stays simple and bright.

**Typical sounds**

- metallic percussion, gongs, cymbals, industrial textures
- inharmonic bells and 'prepared piano' effects
- aggressive layered leads and organs

**Programming it.** Give the three modulators different ratios and different envelopes: several non-integer ratios (5.13, 7.21, 11.37) produce noise-like clusters, harmonic ones (1.00, 2.00, 3.00) a thick tone with movable formants. Because three modulation amounts sum into OP3, small level changes have a large effect; start with them low.

*The bus accumulates three times: this is the maximum number of simultaneous modulators of a single carrier in the DX7.*

**Operator by operator**

| op | role | modulates | modulated by | its output level |
| --- | --- | --- | --- | --- |
| OP6 | modulator (depth 1) | OP3 | — | sets how much this operator modulates OP3 → the brightness of that stage |
| OP5 | modulator (depth 1) | OP3 | — | sets how much this operator modulates OP3 → the brightness of that stage |
| OP4 | modulator (depth 1) | OP3 | — | sets how much this operator modulates OP3 → the brightness of that stage |
| OP3 | carrier | — | OP6, OP5, OP4 | sets the volume of this component |
| OP2 | modulator (depth 1) | OP1 | — (feedback on itself) | sets how much this operator modulates OP1 → the brightness of that stage |
| OP1 | carrier | — | OP2 | sets the volume of this component |

**If the voice comes from a DX7II.** The algorithm itself is identical on a DX7 and on a DX7II: the routing is not part of the 35 bytes of the AMEM supplement, so it converts unchanged. What a DX7II → DX7 move can change is what the operators are asked to do with the DX7II-only parameters (`docs/tool/dx7ii-to-dx7-conversion.md`). Three summed modulators are where the DX7II's finer level and scaling resolution is worth most; on a DX7 the same settings are slightly coarser and the noise-like content can shift. Nothing is lost structurally: the algorithm is identical on both machines.

### Algorithm 13 · three summed modulators, feedback on one of them

| | |
| --- | --- |
| **carriers** | OP1 OP3 (2 of 6 operators reach the output) |
| **modulators** | OP2 → OP1 · OP6 + OP5 + OP4 → OP3 |
| **feedback** | OP6 on itself |
| **formula** | `OP2 → OP1  ;  OP6 + OP5 + OP4 → OP3` |
| **structure** | stack of 2: OP2 → OP1  ;  branch of 4: OP6 + OP5 + OP4 → OP3 |
| **factory ROM1A voices** | none of the 32 voices of Yamaha's original voice ROM uses this algorithm |


```text
┌─────┐  ┌─────┐  ┌─────┐  ┌─────┐
│ OP2 │  │ OP4 │  │ OP5 │  │ OP6 │◀─╮
└──┬──┘  └──┬──┘  └──┬──┘  └──┬──┴──╯
   │        ├────────┴────────┘
┌──▼──┐  ┌──▼──┐
│ OP1 │  │ OP3 │
└──┬──┘  └──┬──┘
   └───┬────┘
       ▼
    OUTPUT
```

**How it sounds.** Algorithm 12 with the feedback moved from OP2 to OP6, one of the three modulators of the main carrier. The dense modulation cluster now contains a sawtooth component, which pushes it towards noise and inharmonic metal, while the second component (OP2→OP1) is perfectly clean. Use it when the metallic layer must be aggressive and the tuned layer must not.

**Typical sounds**

- metal percussion, snare-like noise on top of a tuned note
- clangorous bells and tam-tam
- organs with a percussive upper rank

**Programming it.** OP6's feedback sets how noisy the cluster is; OP4 and OP5 then tune what is left of the harmonic content. Keep OP1's level audible, it is the only entirely predictable part of the sound.

**Operator by operator**

| op | role | modulates | modulated by | its output level |
| --- | --- | --- | --- | --- |
| OP6 | modulator (depth 1) | OP3 | — (feedback on itself) | sets how much this operator modulates OP3 → the brightness of that stage |
| OP5 | modulator (depth 1) | OP3 | — | sets how much this operator modulates OP3 → the brightness of that stage |
| OP4 | modulator (depth 1) | OP3 | — | sets how much this operator modulates OP3 → the brightness of that stage |
| OP3 | carrier | — | OP6, OP5, OP4 | sets the volume of this component |
| OP2 | modulator (depth 1) | OP1 | — | sets how much this operator modulates OP1 → the brightness of that stage |
| OP1 | carrier | — | OP2 | sets the volume of this component |

**If the voice comes from a DX7II.** The algorithm itself is identical on a DX7 and on a DX7II: the routing is not part of the 35 bytes of the AMEM supplement, so it converts unchanged. What a DX7II → DX7 move can change is what the operators are asked to do with the DX7II-only parameters (`docs/tool/dx7ii-to-dx7-conversion.md`). The feedback is inside a three-modulator sum, so it is the parameter most sensitive to a conversion: a small change in feedback or in OP6's level is heard as 'more noise' instead of 'louder'.

### Algorithm 14 · a double-modulated carrier and a plain pair

| | |
| --- | --- |
| **carriers** | OP1 OP3 (2 of 6 operators reach the output) |
| **modulators** | OP2 → OP1 · OP4 → OP3 · OP6 + OP5 → OP4 |
| **feedback** | OP6 on itself |
| **formula** | `OP2 → OP1  ;  OP6 + OP5 → OP4 → OP3` |
| **structure** | stack of 2: OP2 → OP1  ;  stack of 4: OP6 + OP5 → OP4 → OP3 |
| **factory ROM1A voices** | none of the 32 voices of Yamaha's original voice ROM uses this algorithm |


```text
         ┌─────┐  ┌─────┐
         │ OP5 │  │ OP6 │◀─╮
         └──┬──┘  └──┬──┴──╯
            ├────────┘
┌─────┐  ┌──▼──┐
│ OP2 │  │ OP4 │
└──┬──┘  └──┬──┘
   │        │
┌──▼──┐  ┌──▼──┐
│ OP1 │  │ OP3 │
└──┬──┘  └──┬──┘
   └───┬────┘
       ▼
    OUTPUT
```

**How it sounds.** One carrier gets two modulation stages: OP3 is modulated by OP4, which is modulated by OP5 and OP6 at once; OP1 is modulated by OP2. The asymmetry is the point — one component has a two-step spectrum with an extra modulator at the top, the other is a plain pair. It sounds like two related instruments playing together, which is why it is a good home for plucked and struck sounds that need an attack and a ring.

**Typical sounds**

- acoustic guitar, harp, koto and other plucked strings
- marimba and wooden percussion
- two-layer pads where one layer is more complex

**Programming it.** OP5 and OP6 both modulate OP4: use OP5 for the body (ratio 1 or 2) and OP6 for the ring (higher ratio, shorter envelope). OP4's envelope then decides how long the bright part of the second component lasts.

*Same as algorithm 15 with the feedback on OP6 instead of OP2.*

**Operator by operator**

| op | role | modulates | modulated by | its output level |
| --- | --- | --- | --- | --- |
| OP6 | modulator (depth 2) | OP4 | — (feedback on itself) | sets how much this operator modulates OP4 → the brightness of that stage |
| OP5 | modulator (depth 2) | OP4 | — | sets how much this operator modulates OP4 → the brightness of that stage |
| OP4 | modulator (depth 1) | OP3 | OP6, OP5 | sets how much this operator modulates OP3 → the brightness of that stage |
| OP3 | carrier | — | OP4 | sets the volume of this component |
| OP2 | modulator (depth 1) | OP1 | — | sets how much this operator modulates OP1 → the brightness of that stage |
| OP1 | carrier | — | OP2 | sets the volume of this component |

**If the voice comes from a DX7II.** The algorithm itself is identical on a DX7 and on a DX7II: the routing is not part of the 35 bytes of the AMEM supplement, so it converts unchanged. What a DX7II → DX7 move can change is what the operators are asked to do with the DX7II-only parameters (`docs/tool/dx7ii-to-dx7-conversion.md`). The plucked character usually depends on the envelopes of OP5/OP6, which are identical on the DX7; the DX7II-only additions to watch are the pitch EG range (it changes the attack pitch sweep of every operator in the stack) and fractional scaling on OP4.

### Algorithm 15 · a clean double-modulated carrier plus a feedback pair

| | |
| --- | --- |
| **carriers** | OP1 OP3 (2 of 6 operators reach the output) |
| **modulators** | OP2 → OP1 · OP4 → OP3 · OP6 + OP5 → OP4 |
| **feedback** | OP2 on itself |
| **formula** | `OP2 → OP1  ;  OP6 + OP5 → OP4 → OP3` |
| **structure** | stack of 2: OP2 → OP1  ;  stack of 4: OP6 + OP5 → OP4 → OP3 |
| **factory ROM1A voices** | STRINGS 3, STEEL DRUM — 2 of the 32 voices of Yamaha's original voice ROM (Appendix B) |


```text
            ┌─────┐  ┌─────┐
            │ OP5 │  │ OP6 │
            └──┬──┘  └──┬──┘
               ├────────┘
┌─────┐     ┌──▼──┐
│ OP2 │◀─╮  │ OP4 │
└──┬──┴──╯  └──┬──┘
   │           │
┌──▼──┐     ┌──▼──┐
│ OP1 │     │ OP3 │
└──┬──┘     └──┬──┘
   └─────┬─────┘
         ▼
      OUTPUT
```

**How it sounds.** The mirror of algorithm 14: the complex two-modulator carrier is left clean and the simple pair carries the feedback. It is the more predictable of the two, and the one to choose when the second component has to be a bright attack while the main component stays smooth.

**Typical sounds**

- pianos and electric pianos with a percussive lower layer
- string ensembles and steel drums: the factory STRINGS 3 and STEEL DRUM are this algorithm
- flutes and whistles with breath noise
- plucked basses: clean fundamental, dirty attack

**Programming it.** OP2 with feedback is the attack; OP5/OP6 shape the main component (OP5 the body, OP6 the ring). Keeping OP2's envelope shorter than OP5's is what separates the two layers in time.

**Operator by operator**

| op | role | modulates | modulated by | its output level |
| --- | --- | --- | --- | --- |
| OP6 | modulator (depth 2) | OP4 | — | sets how much this operator modulates OP4 → the brightness of that stage |
| OP5 | modulator (depth 2) | OP4 | — | sets how much this operator modulates OP4 → the brightness of that stage |
| OP4 | modulator (depth 1) | OP3 | OP6, OP5 | sets how much this operator modulates OP3 → the brightness of that stage |
| OP3 | carrier | — | OP4 | sets the volume of this component |
| OP2 | modulator (depth 1) | OP1 | — (feedback on itself) | sets how much this operator modulates OP1 → the brightness of that stage |
| OP1 | carrier | — | OP2 | sets the volume of this component |

**If the voice comes from a DX7II.** The algorithm itself is identical on a DX7 and on a DX7II: the routing is not part of the 35 bytes of the AMEM supplement, so it converts unchanged. What a DX7II → DX7 move can change is what the operators are asked to do with the DX7II-only parameters (`docs/tool/dx7ii-to-dx7-conversion.md`). Nothing algorithm-specific: as in the other two-component algorithms, the risk is in the balance between the layers, not in the routing.

### Algorithm 16 · one carrier, three branches (two of them chains)

| | |
| --- | --- |
| **carriers** | OP1 (1 of 6 operators reach the output) |
| **modulators** | OP5 + OP3 + OP2 → OP1 · OP4 → OP3 · OP6 → OP5 |
| **feedback** | OP6 on itself |
| **formula** | `(OP6 → OP5) + (OP4 → OP3) + OP2 → OP1` |
| **structure** | branch of 6: (OP6 → OP5) + (OP4 → OP3) + OP2 → OP1 |
| **factory ROM1A voices** | GUITAR 2, BASS 1, FLUTE 1, TIMPANI — 4 of the 32 voices of Yamaha's original voice ROM (Appendix B) |


```text
         ┌─────┐  ┌─────┐
         │ OP4 │  │ OP6 │◀─╮
         └──┬──┘  └──┬──┴──╯
            │        │
┌─────┐  ┌──▼──┐  ┌──▼──┐
│ OP2 │  │ OP3 │  │ OP5 │
└──┬──┘  └──┬──┘  └──┬──┘
   ├────────┴────────┘
┌──▼──┐
│ OP1 │
└──┬──┘
   │
   ▼
OUTPUT
```

**How it sounds.** A single carrier and everything else modulating it: OP2, the chain OP4→OP3 and the chain OP6→OP5 all arrive at OP1. One carrier means one amplitude envelope for the whole sound, which is what you want for a solo voice, and the three modulation sources can be tuned and shaped independently, which gives a very wide range of spectra inside one note: from a rich brass to a formant-heavy vocal sound.

**Typical sounds**

- solo brass, trombone, trumpet, synth brass
- one-envelope instruments of every family: the factory FLUTE 1, BASS 1, GUITAR 2 and TIMPANI are all this algorithm
- saxophone, clarinet and other solo wind instruments
- string ensembles where one envelope has to carry everything

**Programming it.** OP1's level is the only volume. Build the spectrum with the three sources: the chain OP6↺→OP5 is the main colour, OP4→OP3 the second formant, OP2 the simple brightness. Because everything lands on one operator, the sum of the three levels determines the overall brightness: raise one only while lowering another to keep the balance.

*Two of the three branches are chains, so this algorithm has three usable modulation depths at three different ratios: the classic single-envelope solo layout.*

**Operator by operator**

| op | role | modulates | modulated by | its output level |
| --- | --- | --- | --- | --- |
| OP6 | modulator (depth 2) | OP5 | — (feedback on itself) | sets how much this operator modulates OP5 → the brightness of that stage |
| OP5 | modulator (depth 1) | OP1 | OP6 | sets how much this operator modulates OP1 → the brightness of that stage |
| OP4 | modulator (depth 2) | OP3 | — | sets how much this operator modulates OP3 → the brightness of that stage |
| OP3 | modulator (depth 1) | OP1 | OP4 | sets how much this operator modulates OP1 → the brightness of that stage |
| OP2 | modulator (depth 1) | OP1 | — | sets how much this operator modulates OP1 → the brightness of that stage |
| OP1 | carrier | — | OP5, OP3, OP2 | sets the volume of this component |

**If the voice comes from a DX7II.** The algorithm itself is identical on a DX7 and on a DX7II: the routing is not part of the 35 bytes of the AMEM supplement, so it converts unchanged. What a DX7II → DX7 move can change is what the operators are asked to do with the DX7II-only parameters (`docs/tool/dx7ii-to-dx7-conversion.md`). Keyboard level scaling exists on both machines; EG-bias ranges have separate DX7 function counterparts. Per-operator settings can affect carriers or modulators. A single carrier does not remove the need to assess the actual supplement and performance data.

### Algorithm 17 · one carrier, three branches, feedback on the plain one

| | |
| --- | --- |
| **carriers** | OP1 (1 of 6 operators reach the output) |
| **modulators** | OP5 + OP3 + OP2 → OP1 · OP4 → OP3 · OP6 → OP5 |
| **feedback** | OP2 on itself |
| **formula** | `(OP6 → OP5) + (OP4 → OP3) + OP2 → OP1` |
| **structure** | branch of 6: (OP6 → OP5) + (OP4 → OP3) + OP2 → OP1 |
| **factory ROM1A voices** | BASS 2 — 1 of the 32 voices of Yamaha's original voice ROM (Appendix B) |


```text
            ┌─────┐  ┌─────┐
            │ OP4 │  │ OP6 │
            └──┬──┘  └──┬──┘
               │        │
┌─────┐     ┌──▼──┐  ┌──▼──┐
│ OP2 │◀─╮  │ OP3 │  │ OP5 │
└──┬──┴──╯  └──┬──┘  └──┬──┘
   ├───────────┴────────┘
┌──▼──┐
│ OP1 │
└──┬──┘
   │
   ▼
OUTPUT
```

**How it sounds.** Algorithm 16 with the feedback moved from the head of the OP6→OP5 chain to the plain modulator OP2. The chains stay clean and the simple modulator becomes saw-like: a bright, cutting sound with a very stable harmonic structure, popular for leads that must sit in a mix.

**Typical sounds**

- synth leads, 'solo synth' sounds, brass with a bite
- clavinet and funk keyboards
- aggressive basses

**Programming it.** OP2 with feedback is the master brightness of the only carrier; the other two sources add formants. Since OP2 is not modulated by anything, its spectrum depends only on the feedback value, which makes it the most predictable 'richness' control of the algorithm.

**Operator by operator**

| op | role | modulates | modulated by | its output level |
| --- | --- | --- | --- | --- |
| OP6 | modulator (depth 2) | OP5 | — | sets how much this operator modulates OP5 → the brightness of that stage |
| OP5 | modulator (depth 1) | OP1 | OP6 | sets how much this operator modulates OP1 → the brightness of that stage |
| OP4 | modulator (depth 2) | OP3 | — | sets how much this operator modulates OP3 → the brightness of that stage |
| OP3 | modulator (depth 1) | OP1 | OP4 | sets how much this operator modulates OP1 → the brightness of that stage |
| OP2 | modulator (depth 1) | OP1 | — (feedback on itself) | sets how much this operator modulates OP1 → the brightness of that stage |
| OP1 | carrier | — | OP5, OP3, OP2 | sets the volume of this component |

**If the voice comes from a DX7II.** The algorithm itself is identical on a DX7 and on a DX7II: the routing is not part of the 35 bytes of the AMEM supplement, so it converts unchanged. What a DX7II → DX7 move can change is what the operators are asked to do with the DX7II-only parameters (`docs/tool/dx7ii-to-dx7-conversion.md`). Same as algorithm 16: a single carrier concentrates every conversion error of the operator-level parameters.

### Algorithm 18 · one carrier, three summed branches, one of them a chain

| | |
| --- | --- |
| **carriers** | OP1 (1 of 6 operators reach the output) |
| **modulators** | OP4 + OP3 + OP2 → OP1 · OP5 → OP4 · OP6 → OP5 |
| **feedback** | OP3 on itself |
| **formula** | `(OP6 → OP5 → OP4) + OP3 + OP2 → OP1` |
| **structure** | branch of 6: (OP6 → OP5 → OP4) + OP3 + OP2 → OP1 |
| **factory ROM1A voices** | BRASS 3, PIANO 2, SYN-LEAD 1, REFS WHISL — 4 of the 32 voices of Yamaha's original voice ROM (Appendix B) |


```text
                     ┌─────┐
                     │ OP6 │
                     └──┬──┘
                        │
                     ┌──▼──┐
                     │ OP5 │
                     └──┬──┘
                        │
┌─────┐  ┌─────┐     ┌──▼──┐
│ OP2 │  │ OP3 │◀─╮  │ OP4 │
└──┬──┘  └──┬──┴──╯  └──┬──┘
   ├────────┴───────────┘
┌──▼──┐
│ OP1 │
└──┬──┘
   │
   ▼
OUTPUT
```

**How it sounds.** The densest single-carrier algorithm: OP1 is modulated by OP2, OP3 and OP4 at once, and OP4 is the end of the chain OP6→OP5→OP4. Almost anything can be produced — vocal formants, inharmonic metal, thick brass — and almost nothing is automatically musical: the three levels have to be balanced by ear. It is also the algorithm that shows the DX7's limitation most clearly, because the summed modulation index grows quickly with each level.

**Typical sounds**

- vocal and formant sounds, 'aaah' and 'eeeh' choirs
- clangorous metal, gongs, industrial percussion
- very rich brass and organ tuttis: the factory BRASS 3, SYN-LEAD 1, PIANO 2 and REFS WHISL are this algorithm

**Programming it.** Give the three sources different ratios and different envelopes and keep every level in the lower half of its range; the chain OP6→OP5→OP4 supplies the harmonic series, OP2 and OP3 the extra partials. Because everything is one carrier, the amplitude envelope is the same for the whole sound.

*Three summed modulators, one of them a chain of three: the maximum modulation density of the DX7.*

**Operator by operator**

| op | role | modulates | modulated by | its output level |
| --- | --- | --- | --- | --- |
| OP6 | modulator (depth 3) | OP5 | — | sets how much this operator modulates OP5 → the brightness of that stage |
| OP5 | modulator (depth 2) | OP4 | OP6 | sets how much this operator modulates OP4 → the brightness of that stage |
| OP4 | modulator (depth 1) | OP1 | OP5 | sets how much this operator modulates OP1 → the brightness of that stage |
| OP3 | modulator (depth 1) | OP1 | — (feedback on itself) | sets how much this operator modulates OP1 → the brightness of that stage |
| OP2 | modulator (depth 1) | OP1 | — | sets how much this operator modulates OP1 → the brightness of that stage |
| OP1 | carrier | — | OP4, OP3, OP2 | sets the volume of this component |

**If the voice comes from a DX7II.** The algorithm itself is identical on a DX7 and on a DX7II: the routing is not part of the 35 bytes of the AMEM supplement, so it converts unchanged. What a DX7II → DX7 move can change is what the operators are asked to do with the DX7II-only parameters (`docs/tool/dx7ii-to-dx7-conversion.md`). Fractional scaling acts per operator. On a carrier it changes level; on a modulator it changes downstream timbre. Its effect is not a fixed multiplier of stack depth.

### Algorithm 19 · a shared modulator driving two carriers

| | |
| --- | --- |
| **carriers** | OP1 OP4 OP5 (3 of 6 operators reach the output) |
| **modulators** | OP2 → OP1 · OP3 → OP2 · OP6 → OP4 · OP6 → OP5 |
| **feedback** | OP6 on itself |
| **formula** | `OP3 → OP2 → OP1  ;  OP6 → OP4  ;  OP6 → OP5` |
| **structure** | stack of 3: OP3 → OP2 → OP1  ;  2 stacks of 2: OP6 → OP4, OP6 → OP5 |
| **factory ROM1A voices** | PIANO 1, PIPES 1 — 2 of the 32 voices of Yamaha's original voice ROM (Appendix B) |


```text
┌─────┐
│ OP3 │
└──┬──┘
   │
┌──▼──┐           ┌─────┐
│ OP2 │           │ OP6 │◀─╮
└──┬──┘           └──┬──┴──╯
   │        ┌────────┤
┌──▼──┐  ┌──▼──┐  ┌──▼──┐
│ OP1 │  │ OP4 │  │ OP5 │
└──┬──┘  └──┬──┘  └──┬──┘
   └────────┼────────┘
            ▼
         OUTPUT
```

**How it sounds.** The first 'root' algorithm: OP6, with its feedback, modulates OP4 and OP5 at the same time. Two carriers that receive exactly the same modulation move together as one timbre, so they can be detuned against each other for thickness without the sound breaking apart — the practical way to get a wide unison on the DX7. OP3→OP2→OP1 is a separate three-operator stack for the attack or a second component.

**Typical sounds**

- detuned unison leads, brass sections that must sound as one instrument
- organs with two coupled ranks plus a percussive rank
- basses where a second carrier doubles the fundamental an octave down
- the factory PIANO 1: OP4 at 1.00 and OP5 at 1.58 (about 792 cents above ratio 1), both fed by OP6 as their shared brightness, and the OP3→OP2→OP1 stack for the attack

**Programming it.** Tune OP4 and OP5 to the same ratio for a unison (or to 1.00 and 2.00 for an octave) and detune them a few units against each other; OP6's level then sets the brightness of both at once. The stack OP6↺ alone means one brightness control for the pair.

*First of the algorithms where one modulator drives more than one carrier (the 'root' building block): its level controls both carriers together.*

**Operator by operator**

| op | role | modulates | modulated by | its output level |
| --- | --- | --- | --- | --- |
| OP6 | modulator (depth 1) | OP4, OP5 | — (feedback on itself) | sets how much this operator modulates OP4, OP5 → the brightness of that stage |
| OP5 | carrier | — | OP6 | sets the volume of this component |
| OP4 | carrier | — | OP6 | sets the volume of this component |
| OP3 | modulator (depth 2) | OP2 | — | sets how much this operator modulates OP2 → the brightness of that stage |
| OP2 | modulator (depth 1) | OP1 | OP3 | sets how much this operator modulates OP1 → the brightness of that stage |
| OP1 | carrier | — | OP2 | sets the volume of this component |

**If the voice comes from a DX7II.** The algorithm itself is identical on a DX7 and on a DX7II: the routing is not part of the 35 bytes of the AMEM supplement, so it converts unchanged. What a DX7II → DX7 move can change is what the operators are asked to do with the DX7II-only parameters (`docs/tool/dx7ii-to-dx7-conversion.md`). Carrier ratios and operator detune remain. DX7II unison detune acts between allocated copies of the whole voice, not these carriers, and needs separate reconstruction.

### Algorithm 20 · a shared modulator with feedback plus two summed modulators

| | |
| --- | --- |
| **carriers** | OP1 OP2 OP4 (3 of 6 operators reach the output) |
| **modulators** | OP3 → OP1 · OP3 → OP2 · OP6 + OP5 → OP4 |
| **feedback** | OP3 on itself |
| **formula** | `OP3 → OP1  ;  OP3 → OP2  ;  OP6 + OP5 → OP4` |
| **structure** | 2 stacks of 2: OP3 → OP1, OP3 → OP2  ;  branch of 3: OP6 + OP5 → OP4 |
| **factory ROM1A voices** | none of the 32 voices of Yamaha's original voice ROM uses this algorithm |


```text
┌─────┐              ┌─────┐  ┌─────┐
│ OP3 │◀─╮           │ OP5 │  │ OP6 │
└──┬──┴──╯           └──┬──┘  └──┬──┘
   ├───────────┐        ├────────┘
┌──▼──┐     ┌──▼──┐  ┌──▼──┐
│ OP1 │     │ OP2 │  │ OP4 │
└──┬──┘     └──┬──┘  └──┬──┘
   └─────────┬─┴────────┘
             ▼
          OUTPUT
```

**How it sounds.** Both kinds of sharing in one algorithm: OP3, with feedback, modulates OP1 and OP2 (a saw-like source shared by two carriers), and OP4 is modulated by OP5 and OP6 at once (two formants on one carrier). It is the classic organ-like layout of the middle of the chart: two twinned components plus one independent one.

**Typical sounds**

- organs with coupled ranks (the two shared carriers) and one percussion rank
- harpsichord and other two-rank plucked sounds
- ensemble strings with a shared brightness

**Programming it.** OP3 is the shared brightness of the OP1/OP2 pair: one level sets both. OP5 and OP6 then shape OP4 independently; give them different envelopes to make OP4 evolve while the pair stays static.

**Operator by operator**

| op | role | modulates | modulated by | its output level |
| --- | --- | --- | --- | --- |
| OP6 | modulator (depth 1) | OP4 | — | sets how much this operator modulates OP4 → the brightness of that stage |
| OP5 | modulator (depth 1) | OP4 | — | sets how much this operator modulates OP4 → the brightness of that stage |
| OP4 | carrier | — | OP6, OP5 | sets the volume of this component |
| OP3 | modulator (depth 1) | OP1, OP2 | — (feedback on itself) | sets how much this operator modulates OP1, OP2 → the brightness of that stage |
| OP2 | carrier | — | OP3 | sets the volume of this component |
| OP1 | carrier | — | OP3 | sets the volume of this component |

**If the voice comes from a DX7II.** The algorithm itself is identical on a DX7 and on a DX7II: the routing is not part of the 35 bytes of the AMEM supplement, so it converts unchanged. What a DX7II → DX7 move can change is what the operators are asked to do with the DX7II-only parameters (`docs/tool/dx7ii-to-dx7-conversion.md`). The shared modulator makes two operators move as one, so per-operator DX7II settings (fractional scaling, AMS) on OP1/OP2 are best kept identical in the original: if they are not, part of the doubling is a DX7II artefact that a DX7 will not reproduce.

### Algorithm 21 · two shared modulators driving two pairs of carriers

| | |
| --- | --- |
| **carriers** | OP1 OP2 OP4 OP5 (4 of 6 operators reach the output) |
| **modulators** | OP3 → OP1 · OP3 → OP2 · OP6 → OP4 · OP6 → OP5 |
| **feedback** | OP3 on itself |
| **formula** | `OP3 → OP1  ;  OP3 → OP2  ;  OP6 → OP4  ;  OP6 → OP5` |
| **structure** | 4 stacks of 2: OP3 → OP1, OP3 → OP2, OP6 → OP4, OP6 → OP5 |
| **factory ROM1A voices** | none of the 32 voices of Yamaha's original voice ROM uses this algorithm |


```text
┌─────┐              ┌─────┐
│ OP3 │◀─╮           │ OP6 │
└──┬──┴──╯           └──┬──┘
   ├───────────┐        ├────────┐
┌──▼──┐     ┌──▼──┐  ┌──▼──┐  ┌──▼──┐
│ OP1 │     │ OP2 │  │ OP4 │  │ OP5 │
└──┬──┘     └──┬──┘  └──┬──┘  └──┬──┘
   └───────────┴──┬─────┴────────┘
                  ▼
               OUTPUT
```

**How it sounds.** Four carriers driven by two modulators: OP3 (with feedback) modulates OP1 and OP2, OP6 modulates OP4 and OP5. Both pairs are therefore internally locked in timbre and can be detuned within themselves, which gives two thick, independent components — the widest simple 'two orchestras' algorithm of the DX7.

**Typical sounds**

- thick pads, choirs and string sections in two layers
- organs with two coupled divisions
- wide unison leads with a second detuned layer

**Programming it.** Tune OP1/OP2 and OP4/OP5 as two detuned pairs and use OP3/OP6 as the two brightness controls; keep OP6's envelope independent if the second layer has to enter later. With four carriers the total output level is high, so lower the carrier levels accordingly.

*The algorithm with the most operators feeding the output directly through pairs: four carriers, two of them modulated in pairs.*

**Operator by operator**

| op | role | modulates | modulated by | its output level |
| --- | --- | --- | --- | --- |
| OP6 | modulator (depth 1) | OP4, OP5 | — | sets how much this operator modulates OP4, OP5 → the brightness of that stage |
| OP5 | carrier | — | OP6 | sets the volume of this component |
| OP4 | carrier | — | OP6 | sets the volume of this component |
| OP3 | modulator (depth 1) | OP1, OP2 | — (feedback on itself) | sets how much this operator modulates OP1, OP2 → the brightness of that stage |
| OP2 | carrier | — | OP3 | sets the volume of this component |
| OP1 | carrier | — | OP3 | sets the volume of this component |

**If the voice comes from a DX7II.** The algorithm itself is identical on a DX7 and on a DX7II: the routing is not part of the 35 bytes of the AMEM supplement, so it converts unchanged. What a DX7II → DX7 move can change is what the operators are asked to do with the DX7II-only parameters (`docs/tool/dx7ii-to-dx7-conversion.md`). Operator detune is retained. Unison detune acts between copies of the entire voice, not algorithm carriers; its audible loss depends on active voice mode, not carrier count alone.

### Algorithm 22 · one modulator shared by three carriers

| | |
| --- | --- |
| **carriers** | OP1 OP3 OP4 OP5 (4 of 6 operators reach the output) |
| **modulators** | OP2 → OP1 · OP6 → OP3 · OP6 → OP4 · OP6 → OP5 |
| **feedback** | OP6 on itself |
| **formula** | `OP2 → OP1  ;  OP6 → OP3  ;  OP6 → OP4  ;  OP6 → OP5` |
| **structure** | 4 stacks of 2: OP2 → OP1, OP6 → OP3, OP6 → OP4, OP6 → OP5 |
| **factory ROM1A voices** | BRASS 1, BRASS 2 — 2 of the 32 voices of Yamaha's original voice ROM (Appendix B) |


```text
┌─────┐           ┌─────┐
│ OP2 │           │ OP6 │◀─╮
└──┬──┘           └──┬──┴──╯
   │        ┌────────┼───────────┐
┌──▼──┐  ┌──▼──┐  ┌──▼──┐     ┌──▼──┐
│ OP1 │  │ OP3 │  │ OP4 │     │ OP5 │
└──┬──┘  └──┬──┘  └──┬──┘     └──┬──┘
   └────────┴─────┬──┴───────────┘
                  ▼
               OUTPUT
```

**How it sounds.** OP6, with feedback, drives three carriers (OP3, OP4 and OP5) at once, so three tuned sines receive the same saw-like modulation; OP2→OP1 is a fourth, independent component. The factory BRASS 1 and BRASS 2 are this algorithm, and they show what it is for: BRASS 1 has OP3, OP4 and OP5 at ratio 1.00 with a couple of units of detune between them, brightened together by OP6 at feedback 7, with OP2→OP1 at ratio 0.50 for the low body; BRASS 2 is the same wiring an octave lower, all six operators at 0.50. The same shape is an organist's algorithm: a single brightness control for a three-rank chord, with one rank that can be shaped separately.

**Typical sounds**

- organs and accordions with several coupled ranks
- brass sections: the factory BRASS 1 and BRASS 2 use it with three carriers detuned against each other by a couple of units, at ratio 1.00 in BRASS 1 and an octave lower in BRASS 2
- pads built from a fundamental plus two harmonics, all brightened together
- ensembles where only one part is allowed to change over time

**Programming it.** Choose the ratios of OP3/OP4/OP5 for what you want to hear: a chord of partials (2, 3, 4) for organ-like registrations, or all at 1.00 with a few units of detune spread between them — the factory way — for brass that beats against itself. OP6 then sets how bright the whole group is, so its envelope is a filter-like control over all three carriers at once; OP1 keeps its own modulator and can be shaped separately.

**Operator by operator**

| op | role | modulates | modulated by | its output level |
| --- | --- | --- | --- | --- |
| OP6 | modulator (depth 1) | OP3, OP4, OP5 | — (feedback on itself) | sets how much this operator modulates OP3, OP4, OP5 → the brightness of that stage |
| OP5 | carrier | — | OP6 | sets the volume of this component |
| OP4 | carrier | — | OP6 | sets the volume of this component |
| OP3 | carrier | — | OP6 | sets the volume of this component |
| OP2 | modulator (depth 1) | OP1 | — | sets how much this operator modulates OP1 → the brightness of that stage |
| OP1 | carrier | — | OP2 | sets the volume of this component |

**If the voice comes from a DX7II.** The algorithm itself is identical on a DX7 and on a DX7II: the routing is not part of the 35 bytes of the AMEM supplement, so it converts unchanged. What a DX7II → DX7 move can change is what the operators are asked to do with the DX7II-only parameters (`docs/tool/dx7ii-to-dx7-conversion.md`). Routing is retained. AMS, controller recomposition and performance settings still affect the transfer; three carriers do not guarantee acoustic equivalence.

### Algorithm 23 · one bare carrier, a pair and two shared-modulator carriers

| | |
| --- | --- |
| **carriers** | OP1 OP2 OP4 OP5 (4 of 6 operators reach the output) |
| **modulators** | OP3 → OP2 · OP6 → OP4 · OP6 → OP5 |
| **feedback** | OP6 on itself |
| **formula** | `OP1  ;  OP3 → OP2  ;  OP6 → OP4  ;  OP6 → OP5` |
| **structure** | 3 stacks of 2: OP3 → OP2, OP6 → OP4, OP6 → OP5  ;  carrier only: OP1 |
| **factory ROM1A voices** | VIBE 1 — 1 of the 32 voices of Yamaha's original voice ROM (Appendix B) |


```text
         ┌─────┐  ┌─────┐
         │ OP3 │  │ OP6 │◀─╮
         └──┬──┘  └──┬──┴──╯
            │        ├───────────┐
┌─────┐  ┌──▼──┐  ┌──▼──┐     ┌──▼──┐
│ OP1 │  │ OP2 │  │ OP4 │     │ OP5 │
└──┬──┘  └──┬──┘  └──┬──┘     └──┬──┘
   └────────┴─────┬──┴───────────┘
                  ▼
               OUTPUT
```

**How it sounds.** Mostly additive: OP1 is bare, OP3 modulates OP2, and the feedback modulator OP6 drives OP4 and OP5 together. It is the shape to use when a sound is built from sines and only the upper partials should be coloured.

**Typical sounds**

- organs and additive pads with a clean fundamental
- bells and vibraphones: the factory VIBE 1 puts the modulated pair at ratio 14.00 over three additive partials
- bell-like sounds where two partials brighten together
- layered basses: clean sine fundamental plus coloured harmonics

**Programming it.** Tune OP4/OP5 as harmonics above OP6's ratio and let OP6's level set their brightness; keep OP1 (the pure sine) at a modest level for the fundamental, and OP3 above OP2 for the third component.

**Operator by operator**

| op | role | modulates | modulated by | its output level |
| --- | --- | --- | --- | --- |
| OP6 | modulator (depth 1) | OP4, OP5 | — (feedback on itself) | sets how much this operator modulates OP4, OP5 → the brightness of that stage |
| OP5 | carrier | — | OP6 | sets the volume of this component |
| OP4 | carrier | — | OP6 | sets the volume of this component |
| OP3 | modulator (depth 1) | OP2 | — | sets how much this operator modulates OP2 → the brightness of that stage |
| OP2 | carrier | — | OP3 | sets the volume of this component |
| OP1 | carrier | — | — | sets the volume of this component |

**If the voice comes from a DX7II.** The algorithm itself is identical on a DX7 and on a DX7II: the routing is not part of the 35 bytes of the AMEM supplement, so it converts unchanged. What a DX7II → DX7 move can change is what the operators are asked to do with the DX7II-only parameters (`docs/tool/dx7ii-to-dx7-conversion.md`). Routing is retained. AMS, scaling and controller/performance settings can still affect additive components; topology does not make discarding those settings harmless.

### Algorithm 24 · five carriers, one of them shared

| | |
| --- | --- |
| **carriers** | OP1 OP2 OP3 OP4 OP5 (5 of 6 operators reach the output) |
| **modulators** | OP6 → OP3 · OP6 → OP4 · OP6 → OP5 |
| **feedback** | OP6 on itself |
| **formula** | `OP1  ;  OP2  ;  OP6 → OP3  ;  OP6 → OP4  ;  OP6 → OP5` |
| **structure** | 3 stacks of 2: OP6 → OP3, OP6 → OP4, OP6 → OP5  ;  carrier only: OP1, OP2 |
| **factory ROM1A voices** | none of the 32 voices of Yamaha's original voice ROM uses this algorithm |


```text
                           ┌─────┐
                           │ OP6 │◀─╮
                           └──┬──┴──╯
                     ┌────────┼───────────┐
┌─────┐  ┌─────┐  ┌──▼──┐  ┌──▼──┐     ┌──▼──┐
│ OP1 │  │ OP2 │  │ OP3 │  │ OP4 │     │ OP5 │
└──┬──┘  └──┬──┘  └──┬──┘  └──┬──┘     └──┬──┘
   └────────┴────────┴┬───────┴───────────┘
                      ▼
                   OUTPUT
```

**How it sounds.** Five carriers and a single modulator: OP6 (which also carries the feedback) modulates OP3, OP4 and OP5 together, while OP1 and OP2 are bare sines. The sound is additive with a common 'sheen' on the upper three partials — a very clean way to build a spectrum where only the upper part moves.

**Typical sounds**

- drawbar organs, additive pads
- glassy and bell-like tones with a fixed fundamental
- test and calibration sounds: sine plus controlled harmonics

**Programming it.** OP1/OP2 set the fundamental and the second harmonic cleanly; OP3/OP4/OP5 are tuned to 3, 4, 5 (or any other set of partials) and share OP6 as their shared brightness contour. Each carrier keeps its own amplitude envelope; OP6 does not replace those volume envelopes.

**Operator by operator**

| op | role | modulates | modulated by | its output level |
| --- | --- | --- | --- | --- |
| OP6 | modulator (depth 1) | OP3, OP4, OP5 | — (feedback on itself) | sets how much this operator modulates OP3, OP4, OP5 → the brightness of that stage |
| OP5 | carrier | — | OP6 | sets the volume of this component |
| OP4 | carrier | — | OP6 | sets the volume of this component |
| OP3 | carrier | — | OP6 | sets the volume of this component |
| OP2 | carrier | — | — | sets the volume of this component |
| OP1 | carrier | — | — | sets the volume of this component |

**If the voice comes from a DX7II.** The algorithm itself is identical on a DX7 and on a DX7II: the routing is not part of the 35 bytes of the AMEM supplement, so it converts unchanged. What a DX7II → DX7 move can change is what the operators are asked to do with the DX7II-only parameters (`docs/tool/dx7ii-to-dx7-conversion.md`). OP6's modulation and each carrier envelope are retained. Supplement settings on carriers still matter; keeping carrier levels alone does not establish preservation of the sound.

### Algorithm 25 · five carriers, one modulator on two of them

| | |
| --- | --- |
| **carriers** | OP1 OP2 OP3 OP4 OP5 (5 of 6 operators reach the output) |
| **modulators** | OP6 → OP4 · OP6 → OP5 |
| **feedback** | OP6 on itself |
| **formula** | `OP1  ;  OP2  ;  OP3  ;  OP6 → OP4  ;  OP6 → OP5` |
| **structure** | 2 stacks of 2: OP6 → OP4, OP6 → OP5  ;  carrier only: OP1, OP2, OP3 |
| **factory ROM1A voices** | none of the 32 voices of Yamaha's original voice ROM uses this algorithm |


```text
                                    ┌─────┐
                                    │ OP6 │◀─╮
                                    └──┬──┴──╯
                              ┌────────┤
┌─────┐  ┌─────┐  ┌─────┐  ┌──▼──┐  ┌──▼──┐
│ OP1 │  │ OP2 │  │ OP3 │  │ OP4 │  │ OP5 │
└──┬──┘  └──┬──┘  └──┬──┘  └──┬──┘  └──┬──┘
   └────────┴────────┼────────┴────────┘
                     ▼
                  OUTPUT
```

**How it sounds.** The most additive algorithm with a modulated pair: five carriers, of which OP4 and OP5 are both modulated by OP6. Sines at the base, a pair of related partials on top, one shared brightness control. It is the classic choice for organ registrations and for anything that has to be built from scratch as a spectrum.

**Typical sounds**

- organs, accordions, glass harmonica
- additive pads and choirs built from pure partials
- the 'all sines' test patch: with OP6 at zero this is five additively mixed sines

**Programming it.** Set OP1..OP5 as the partials you want (they are all carriers) and use OP6 to colour the pair OP4/OP5. With OP6's level at zero the algorithm is pure additive synthesis. With OP6 nonzero, self-feedback changes the modulation heard through OP4 and OP5.

*The 'organ' algorithm: the largest number of carriers (five) with a single modulator left over.*

**Operator by operator**

| op | role | modulates | modulated by | its output level |
| --- | --- | --- | --- | --- |
| OP6 | modulator (depth 1) | OP4, OP5 | — (feedback on itself) | sets how much this operator modulates OP4, OP5 → the brightness of that stage |
| OP5 | carrier | — | OP6 | sets the volume of this component |
| OP4 | carrier | — | OP6 | sets the volume of this component |
| OP3 | carrier | — | — | sets the volume of this component |
| OP2 | carrier | — | — | sets the volume of this component |
| OP1 | carrier | — | — | sets the volume of this component |

**If the voice comes from a DX7II.** The algorithm itself is identical on a DX7 and on a DX7II: the routing is not part of the 35 bytes of the AMEM supplement, so it converts unchanged. What a DX7II → DX7 move can change is what the operators are asked to do with the DX7II-only parameters (`docs/tool/dx7ii-to-dx7-conversion.md`). Carrier ratios and operator detune remain. Unison detune acts on whole-voice copies; AMS, scaling and controller/performance effects must be assessed from the actual source.

### Algorithm 26 · a pair, a bare carrier, and two summed modulators

| | |
| --- | --- |
| **carriers** | OP1 OP2 OP4 (3 of 6 operators reach the output) |
| **modulators** | OP3 → OP2 · OP6 + OP5 → OP4 |
| **feedback** | OP6 on itself |
| **formula** | `OP1  ;  OP3 → OP2  ;  OP6 + OP5 → OP4` |
| **structure** | stack of 2: OP3 → OP2  ;  branch of 3: OP6 + OP5 → OP4  ;  carrier only: OP1 |
| **factory ROM1A voices** | none of the 32 voices of Yamaha's original voice ROM uses this algorithm |


```text
         ┌─────┐  ┌─────┐  ┌─────┐
         │ OP3 │  │ OP5 │  │ OP6 │◀─╮
         └──┬──┘  └──┬──┘  └──┬──┴──╯
            │        ├────────┘
┌─────┐  ┌──▼──┐  ┌──▼──┐
│ OP1 │  │ OP2 │  │ OP4 │
└──┬──┘  └──┬──┘  └──┬──┘
   └────────┼────────┘
            ▼
         OUTPUT
```

**How it sounds.** Three carriers with three different roles: OP1 is bare, OP2 is modulated by OP3, and OP4 is modulated by both OP5 and OP6 (one of them carrying the feedback). A compact, useful layout for sounds that need a clean component, a medium one and a rich one at the same time.

**Typical sounds**

- plucked and struck instruments with a clear attack
- organs with a percussive rank
- basses with a defined fundamental and a coloured upper part

**Programming it.** OP4 (with OP5 and OP6) is the rich component, OP2 the medium one, OP1 the clean one; their three carrier envelopes are independent, which makes this a good algorithm for imitating an instrument whose parts decay at different rates.

**Operator by operator**

| op | role | modulates | modulated by | its output level |
| --- | --- | --- | --- | --- |
| OP6 | modulator (depth 1) | OP4 | — (feedback on itself) | sets how much this operator modulates OP4 → the brightness of that stage |
| OP5 | modulator (depth 1) | OP4 | — | sets how much this operator modulates OP4 → the brightness of that stage |
| OP4 | carrier | — | OP6, OP5 | sets the volume of this component |
| OP3 | modulator (depth 1) | OP2 | — | sets how much this operator modulates OP2 → the brightness of that stage |
| OP2 | carrier | — | OP3 | sets the volume of this component |
| OP1 | carrier | — | — | sets the volume of this component |

**If the voice comes from a DX7II.** The algorithm itself is identical on a DX7 and on a DX7II: the routing is not part of the 35 bytes of the AMEM supplement, so it converts unchanged. What a DX7II → DX7 move can change is what the operators are asked to do with the DX7II-only parameters (`docs/tool/dx7ii-to-dx7-conversion.md`). AMS and scaling can affect carriers and modulators. Check actual settings on all six operators; the register distinguishes remapping from settings a DX7 voice file cannot hold.

### Algorithm 27 · a feedback pair, a bare carrier, and a clean pair

| | |
| --- | --- |
| **carriers** | OP1 OP2 OP4 (3 of 6 operators reach the output) |
| **modulators** | OP3 → OP2 · OP6 + OP5 → OP4 |
| **feedback** | OP3 on itself |
| **formula** | `OP1  ;  OP3 → OP2  ;  OP6 + OP5 → OP4` |
| **structure** | stack of 2: OP3 → OP2  ;  branch of 3: OP6 + OP5 → OP4  ;  carrier only: OP1 |
| **factory ROM1A voices** | none of the 32 voices of Yamaha's original voice ROM uses this algorithm |


```text
         ┌─────┐     ┌─────┐  ┌─────┐
         │ OP3 │◀─╮  │ OP5 │  │ OP6 │
         └──┬──┴──╯  └──┬──┘  └──┬──┘
            │           ├────────┘
┌─────┐  ┌──▼──┐     ┌──▼──┐
│ OP1 │  │ OP2 │     │ OP4 │
└──┬──┘  └──┬──┘     └──┬──┘
   └────────┴┬──────────┘
             ▼
          OUTPUT
```

**How it sounds.** Algorithm 26 with the feedback moved to OP3, the modulator of the middle carrier. The result is a clean rich component (OP5/OP6 → OP4) and a saw-like middle component, with OP1 still bare. Slightly more 'electronic' sounding than 26 and a good source of bright, stable harmonics.

**Typical sounds**

- clavinet, electric piano, DX-style 'analogue' basses
- brass and reeds with a buzzy edge
- layered leads: clean fundamental, buzzy middle, clean top

**Programming it.** Feedback on OP3 sets the buzz of the middle component only; OP5 and OP6 shape the rich one. Keeping OP1 bare is what preserves the pitch clarity of the sound.

**Operator by operator**

| op | role | modulates | modulated by | its output level |
| --- | --- | --- | --- | --- |
| OP6 | modulator (depth 1) | OP4 | — | sets how much this operator modulates OP4 → the brightness of that stage |
| OP5 | modulator (depth 1) | OP4 | — | sets how much this operator modulates OP4 → the brightness of that stage |
| OP4 | carrier | — | OP6, OP5 | sets the volume of this component |
| OP3 | modulator (depth 1) | OP2 | — (feedback on itself) | sets how much this operator modulates OP2 → the brightness of that stage |
| OP2 | carrier | — | OP3 | sets the volume of this component |
| OP1 | carrier | — | — | sets the volume of this component |

**If the voice comes from a DX7II.** The algorithm itself is identical on a DX7 and on a DX7II: the routing is not part of the 35 bytes of the AMEM supplement, so it converts unchanged. What a DX7II → DX7 move can change is what the operators are asked to do with the DX7II-only parameters (`docs/tool/dx7ii-to-dx7-conversion.md`). AMS is shared by both machines; the DX7II extends its range to 0-7. Values above 3 are remapped to the DX7 range, and the register states which operators and settings actually change.

### Algorithm 28 · a feedback three-operator stack, a plain pair and a bare carrier

| | |
| --- | --- |
| **carriers** | OP1 OP3 OP6 (3 of 6 operators reach the output) |
| **modulators** | OP2 → OP1 · OP4 → OP3 · OP5 → OP4 |
| **feedback** | OP5 on itself |
| **formula** | `OP2 → OP1  ;  OP5 → OP4 → OP3  ;  OP6` |
| **structure** | stack of 2: OP2 → OP1  ;  stack of 3: OP5 → OP4 → OP3  ;  carrier only: OP6 |
| **factory ROM1A voices** | none of the 32 voices of Yamaha's original voice ROM uses this algorithm |


```text
         ┌─────┐
         │ OP5 │◀─╮
         └──┬──┴──╯
            │
┌─────┐  ┌──▼──┐
│ OP2 │  │ OP4 │
└──┬──┘  └──┬──┘
   │        │
┌──▼──┐  ┌──▼──┐     ┌─────┐
│ OP1 │  │ OP3 │     │ OP6 │
└──┬──┘  └──┬──┘     └──┬──┘
   └────────┴┬──────────┘
             ▼
          OUTPUT
```

**How it sounds.** One three-operator stack with feedback (OP5↺→OP4→OP3), a plain pair (OP2→OP1) and a bare carrier (OP6). Three components, each with its own envelope, and only one of them modulated twice: a compact and very controllable layout, used a lot for basses and organs where one part must be rich and the others plain.

**Typical sounds**

- bass sounds with a buzzy overtone and a clean fundamental
- organs: one bright rank plus two plain ones
- electric piano with a separate bell component

**Programming it.** OP5's feedback and OP4's level shape the coloured component; OP6 is a free extra sine, which is worth using as the fundamental if OP3's component is too complex, or as an extra partial an octave above.

**Operator by operator**

| op | role | modulates | modulated by | its output level |
| --- | --- | --- | --- | --- |
| OP6 | carrier | — | — | sets the volume of this component |
| OP5 | modulator (depth 2) | OP4 | — (feedback on itself) | sets how much this operator modulates OP4 → the brightness of that stage |
| OP4 | modulator (depth 1) | OP3 | OP5 | sets how much this operator modulates OP3 → the brightness of that stage |
| OP3 | carrier | — | OP4 | sets the volume of this component |
| OP2 | modulator (depth 1) | OP1 | — | sets how much this operator modulates OP1 → the brightness of that stage |
| OP1 | carrier | — | OP2 | sets the volume of this component |

**If the voice comes from a DX7II.** The algorithm itself is identical on a DX7 and on a DX7II: the routing is not part of the 35 bytes of the AMEM supplement, so it converts unchanged. What a DX7II → DX7 move can change is what the operators are asked to do with the DX7II-only parameters (`docs/tool/dx7ii-to-dx7-conversion.md`). A bare carrier (OP6) is the safest part of any converted voice, so this algorithm gives a converter a fallback: if the modulated components change, the bare sine keeps the pitch and the body of the sound.

### Algorithm 29 · two pairs and two bare carriers

| | |
| --- | --- |
| **carriers** | OP1 OP2 OP3 OP5 (4 of 6 operators reach the output) |
| **modulators** | OP4 → OP3 · OP6 → OP5 |
| **feedback** | OP6 on itself |
| **formula** | `OP1  ;  OP2  ;  OP4 → OP3  ;  OP6 → OP5` |
| **structure** | 2 stacks of 2: OP4 → OP3, OP6 → OP5  ;  carrier only: OP1, OP2 |
| **factory ROM1A voices** | none of the 32 voices of Yamaha's original voice ROM uses this algorithm |


```text
                  ┌─────┐  ┌─────┐
                  │ OP4 │  │ OP6 │◀─╮
                  └──┬──┘  └──┬──┴──╯
                     │        │
┌─────┐  ┌─────┐  ┌──▼──┐  ┌──▼──┐
│ OP1 │  │ OP2 │  │ OP3 │  │ OP5 │
└──┬──┘  └──┬──┘  └──┬──┘  └──┬──┘
   └────────┴───┬────┴────────┘
                ▼
             OUTPUT
```

**How it sounds.** Four carriers, two of them modulated once: almost additive, with two coloured partials and two clean sines. A general-purpose 'build the spectrum yourself' algorithm.

**Typical sounds**

- organs and additive pads with two bright partials
- bell and marimba sounds where only some partials are coloured
- layered basses and twinned leads

**Programming it.** Two independent brightness controls (OP4 for OP3, OP6 for OP5), the same feedback caveat as in the other 'one modulator per carrier' algorithms: the self loop of OP6 only matters when OP5 is audible.

**Operator by operator**

| op | role | modulates | modulated by | its output level |
| --- | --- | --- | --- | --- |
| OP6 | modulator (depth 1) | OP5 | — (feedback on itself) | sets how much this operator modulates OP5 → the brightness of that stage |
| OP5 | carrier | — | OP6 | sets the volume of this component |
| OP4 | modulator (depth 1) | OP3 | — | sets how much this operator modulates OP3 → the brightness of that stage |
| OP3 | carrier | — | OP4 | sets the volume of this component |
| OP2 | carrier | — | — | sets the volume of this component |
| OP1 | carrier | — | — | sets the volume of this component |

**If the voice comes from a DX7II.** The algorithm itself is identical on a DX7 and on a DX7II: the routing is not part of the 35 bytes of the AMEM supplement, so it converts unchanged. What a DX7II → DX7 move can change is what the operators are asked to do with the DX7II-only parameters (`docs/tool/dx7ii-to-dx7-conversion.md`). Nothing algorithm-specific is lost; four carriers mean four independent volume envelopes, which survive the conversion unchanged.

### Algorithm 30 · a feedback three-operator stack and three bare carriers

| | |
| --- | --- |
| **carriers** | OP1 OP2 OP3 OP6 (4 of 6 operators reach the output) |
| **modulators** | OP4 → OP3 · OP5 → OP4 |
| **feedback** | OP5 on itself |
| **formula** | `OP1  ;  OP2  ;  OP5 → OP4 → OP3  ;  OP6` |
| **structure** | stack of 3: OP5 → OP4 → OP3  ;  carrier only: OP1, OP2, OP6 |
| **factory ROM1A voices** | none of the 32 voices of Yamaha's original voice ROM uses this algorithm |


```text
                  ┌─────┐
                  │ OP5 │◀─╮
                  └──┬──┴──╯
                     │
                  ┌──▼──┐
                  │ OP4 │
                  └──┬──┘
                     │
┌─────┐  ┌─────┐  ┌──▼──┐     ┌─────┐
│ OP1 │  │ OP2 │  │ OP3 │     │ OP6 │
└──┬──┘  └──┬──┘  └──┬──┘     └──┬──┘
   └────────┴─────┬──┴───────────┘
                  ▼
               OUTPUT
```

**How it sounds.** One three-operator stack (OP5↺→OP4→OP3) plus three bare carriers: OP1, OP2 and OP6. It is among the sparsest of the 'feedback plus carriers' algorithms: a single complex component with plenty of room around it.

**Typical sounds**

- solo instruments with a simple low-partial backing
- organs with one bright rank
- basses and bass clarinets

**Programming it.** Keep OP3's component as the main body and use OP6/OP2 as extra sines (fundamental doubling, fifth, octave); the feedback on OP5 only affects that one chain.

**Operator by operator**

| op | role | modulates | modulated by | its output level |
| --- | --- | --- | --- | --- |
| OP6 | carrier | — | — | sets the volume of this component |
| OP5 | modulator (depth 2) | OP4 | — (feedback on itself) | sets how much this operator modulates OP4 → the brightness of that stage |
| OP4 | modulator (depth 1) | OP3 | OP5 | sets how much this operator modulates OP3 → the brightness of that stage |
| OP3 | carrier | — | OP4 | sets the volume of this component |
| OP2 | carrier | — | — | sets the volume of this component |
| OP1 | carrier | — | — | sets the volume of this component |

**If the voice comes from a DX7II.** The algorithm itself is identical on a DX7 and on a DX7II: the routing is not part of the 35 bytes of the AMEM supplement, so it converts unchanged. What a DX7II → DX7 move can change is what the operators are asked to do with the DX7II-only parameters (`docs/tool/dx7ii-to-dx7-conversion.md`). The three bare carriers retain their routing, but AMS/scaling and controller/performance data can still change their levels. Carrier count does not guarantee preservation of the sound.

### Algorithm 31 · five carriers, one modulated by a feedback modulator

| | |
| --- | --- |
| **carriers** | OP1 OP2 OP3 OP4 OP5 (5 of 6 operators reach the output) |
| **modulators** | OP6 → OP5 |
| **feedback** | OP6 on itself |
| **formula** | `OP1  ;  OP2  ;  OP3  ;  OP4  ;  OP6 → OP5` |
| **structure** | stack of 2: OP6 → OP5  ;  carrier only: OP1, OP2, OP3, OP4 |
| **factory ROM1A voices** | none of the 32 voices of Yamaha's original voice ROM uses this algorithm |


```text
                                    ┌─────┐
                                    │ OP6 │◀─╮
                                    └──┬──┴──╯
                                       │
┌─────┐  ┌─────┐  ┌─────┐  ┌─────┐  ┌──▼──┐
│ OP1 │  │ OP2 │  │ OP3 │  │ OP4 │  │ OP5 │
└──┬──┘  └──┬──┘  └──┬──┘  └──┬──┘  └──┬──┘
   └────────┴────────┼────────┴────────┘
                     ▼
                  OUTPUT
```

**How it sounds.** Almost purely additive: five carriers, and only OP5 is modulated — by OP6, which carries the feedback. It is the algorithm for a sound that is four clean sines plus one saw-like partial.

**Typical sounds**

- organs and simple additive tones with one bright rank
- the 'one sawtooth plus four sines' recipe
- test sounds: five sines can be tuned to any interval set

**Programming it.** Four sines plus a saw: set OP6's feedback to taste, OP6's level as the brightness of the fifth component. Everything else is level and envelope work.

**Operator by operator**

| op | role | modulates | modulated by | its output level |
| --- | --- | --- | --- | --- |
| OP6 | modulator (depth 1) | OP5 | — (feedback on itself) | sets how much this operator modulates OP5 → the brightness of that stage |
| OP5 | carrier | — | OP6 | sets the volume of this component |
| OP4 | carrier | — | — | sets the volume of this component |
| OP3 | carrier | — | — | sets the volume of this component |
| OP2 | carrier | — | — | sets the volume of this component |
| OP1 | carrier | — | — | sets the volume of this component |

**If the voice comes from a DX7II.** The algorithm itself is identical on a DX7 and on a DX7II: the routing is not part of the 35 bytes of the AMEM supplement, so it converts unchanged. What a DX7II → DX7 move can change is what the operators are asked to do with the DX7II-only parameters (`docs/tool/dx7ii-to-dx7-conversion.md`). Five carriers do not establish a lossless transfer. DX7II unison detune acts between whole-voice copies; controller, scaling and performance settings remain separate considerations.

### Algorithm 32 · six carriers, no modulation

| | |
| --- | --- |
| **carriers** | OP1 OP2 OP3 OP4 OP5 OP6 (6 of 6 operators reach the output) |
| **modulators** | none: all six operators are carriers |
| **feedback** | OP6 on itself |
| **formula** | `OP1  ;  OP2  ;  OP3  ;  OP4  ;  OP5  ;  OP6` |
| **structure** | carrier only: OP1, OP2, OP3, OP4, OP5, OP6 |
| **factory ROM1A voices** | E.ORGAN 1 — 1 of the 32 voices of Yamaha's original voice ROM (Appendix B) |


```text
┌─────┐  ┌─────┐  ┌─────┐  ┌─────┐  ┌─────┐  ┌─────┐
│ OP1 │  │ OP2 │  │ OP3 │  │ OP4 │  │ OP5 │  │ OP6 │◀─╮
└──┬──┘  └──┬──┘  └──┬──┘  └──┬──┘  └──┬──┘  └──┬──┴──╯
   └────────┴────────┴───┬────┴────────┴────────┘
                         ▼
                      OUTPUT
```

**How it sounds.** All six operators feed the output directly. With feedback at zero, each can contribute a sine component. Raising feedback can give OP6 a richer, sometimes saw-like spectrum without changing the other five.

**Typical sounds**

- additive organs, drawbar registrations, sine stacks: the factory E.ORGAN 1 is this algorithm with the six operators at ratios 0.50 / 1.01 / 1.50 / 0.50 / 1.00 / 3.00, detuned against each other
- five sine components plus a brighter layer from OP6
- diagnostics: isolate one carrier at a time to compare frequencies

**Programming it.** Everything is a carrier: six levels and six envelopes make the sound, and the frequency ratios choose the partials. OP6's feedback is the only shaping control; at zero the algorithm is pure additive synthesis.

*No modulation between operators: the only algorithm in which feedback sits on a carrier that nothing else uses. Feedback still changes OP6's audible waveform even though it modulates no other operator.*

**Operator by operator**

| op | role | modulates | modulated by | its output level |
| --- | --- | --- | --- | --- |
| OP6 | carrier | — | — (feedback on itself) | sets the volume of this component |
| OP5 | carrier | — | — | sets the volume of this component |
| OP4 | carrier | — | — | sets the volume of this component |
| OP3 | carrier | — | — | sets the volume of this component |
| OP2 | carrier | — | — | sets the volume of this component |
| OP1 | carrier | — | — | sets the volume of this component |

**If the voice comes from a DX7II.** The algorithm itself is identical on a DX7 and on a DX7II: the routing is not part of the 35 bytes of the AMEM supplement, so it converts unchanged. What a DX7II → DX7 move can change is what the operators are asked to do with the DX7II-only parameters (`docs/tool/dx7ii-to-dx7-conversion.md`). Six carrier routes are retained. Carrier AMS/scaling can change their levels; unison detune acts between whole-voice copies. Read the source register rather than inferring fidelity from routing.

---

## Where this data comes from

The chart, the software tables and the renderers answer different questions:

* **Dexed** `source/msfa/fm_core.cc`: all 32 rows of `FmCore::algorithms`
  matched `DEXED_TABLE` on 2026-12-29. These are software flags, not the
  OPS ROM encoding. Tests compare the local rows with the declared graphs.
  For algorithms 4 and 6 the decoder reads the return from OP4 and OP5
  respectively to OP6. Dexed's generic feedback branch tests both flags
  on one operator and does not implement these multi-operator loops.
  The OPL engine also uses self-feedback. Dexed's `EngineMkI::render`
  uses `compute_fb3` and `compute_fb2` for the two stack returns.
  Hexter explicitly saves feedback from OP4 and OP5 in those cases;
  see [feedback](feedback.md) §7 for the engine comparison.
* the **algorithm chart printed on the DX7** itself (32 panels, carriers
  shaded, feedback drawn as a loop), checked panel by panel while writing
  this file;
* **hexter** `src/dx7_voice_render.c`, which spells every algorithm out by
  hand, e.g. `output = op(OP_3, op(OP_5, op_sfb(OP_6, fb)) + op(OP_4, 0)) +
  op(OP_1, op(OP_2, 0))` for algorithm 7.

The DX7 owner's manual supplies the vocabulary (stack, carrier, modulator)
and the behaviour of the feedback; the per-algorithm timbre notes are FM
practice, not vendor documentation, and they are cross-checked against the
factory voices of Appendix B.

---

## Appendix A — how each claim was verified

| claim | source | kind |
| --- | --- | --- |
| the routing of the 32 algorithms: carriers, modulators, feedback | DX7 chart and local graph checks against the Dexed table; hexter provides a separate implementation | chart and software comparison |
| algorithm 1 has OP1 and OP3 as carriers and the feedback on OP6 | the Yamaha sentence quoted above (DX7 Operating Manual, *FM Tone Generation, 3. Algorithms*) | official |
| on a carrier the envelope is the volume, on a modulator it is the timbre | same manual, *FM Tone Generation in the DX7, 3) Envelope Data* | official |
| one feedback operator per algorithm, range 0-7, more feedback = more harmonics and eventually noise | same manual, *Edit Mode, FEEDBACK* | official |
| algorithms 4 and 6 return the feedback to the top modulator of the stack instead of to the operator itself | DX7 manual, *Feedback is available in every algorithm* (p. 30 of the printed manual, transcribed at manualsonline) and the independent analysis at futur3soundz | official + independent |
| operators are processed OP6 → OP1 and the modulation buses accumulate, which is how two or three modulators are summed onto one carrier | Dexed's table semantics, hexter's nested sums (`op(A, x) + op(B, y)`) and the die-level description at righto.com | primary evidence |
| the DX7II has the same 32 algorithms | DX7II FD/D Owner's Manual (*“The basic Voice of the new DX is almost exactly the same as that of the original DX7”*) and the shared algorithm field in the voice layout; neither alone verifies the internal implementation | design and format evidence |
| the 4-operator algorithms of the DX9, and later of the OPM/OPN chips, are the DX7 algorithms 1, 14, 8, 7, 5, 22, 31 and 32 | the gist "Algorithms", yamahadx9.com and the Synth-DIY wiki, which agree | community, three sources |
| the vocabulary of the four building blocks (stacked, branch, root, carrier only) and the count of 12 distinct blocks | tinyloops, "DX7 algorithms" and "algorithm building blocks" | community |
| the timbre notes (what each algorithm makes easy to program, and which instruments they suit) | FM practice, cross-checked against the 32 factory voices of ROM1A (Appendix B); **not** vendor documentation | practice + evidence |
| which DX7II-only parameter lands on which operator during a DX7II → DX7 conversion | `dx7ii-to-dx7-conversion.md` describes this tool's decisions, not a Yamaha conversion standard | this repo |
| the algorithm number is stored in the DX7 half of a voice (offset 110), not in the DX7II supplement | `dx7ii-sysex-format.md` §5, checked against every voice record of a DX7II all-data dump | this repo |

## Appendix B — the factory ROM1A voices and their algorithms

ROM1A is the cartridge Yamaha shipped with the DX7 (and the source of the
factory voice names everyone knows). These are its 32 voices with the
algorithm and feedback amount each one uses — evidence for the timbre notes
of the sections above, not proof of universal timbre behaviour.
The external listing of slot 11, E.PIANO 1, gives feedback 0, while the
locally decoded ROM1A record in this table has feedback 6. That difference
is explicit: source attribution is not a claim of exact agreement.

| slot | voice | algorithm | feedback |
| --- | --- | --- | --- |
| 1 | BRASS 1 | 22 | 7 |
| 2 | BRASS 2 | 22 | 7 |
| 3 | BRASS 3 | 18 | 6 |
| 4 | STRINGS 1 | 2 | 7 |
| 5 | STRINGS 2 | 2 | 7 |
| 6 | STRINGS 3 | 15 | 7 |
| 7 | ORCHESTRA | 2 | 7 |
| 8 | PIANO 1 | 19 | 6 |
| 9 | PIANO 2 | 18 | 5 |
| 10 | PIANO 3 | 3 | 4 |
| 11 | E.PIANO 1 | 5 | 6 |
| 12 | GUITAR 1 | 8 | 7 |
| 13 | GUITAR 2 | 16 | 7 |
| 14 | SYN-LEAD 1 | 18 | 7 |
| 15 | BASS 1 | 16 | 7 |
| 16 | BASS 2 | 17 | 7 |
| 17 | E.ORGAN 1 | 32 | 0 |
| 18 | PIPES 1 | 19 | 7 |
| 19 | HARPSICH 1 | 5 | 1 |
| 20 | CLAV 1 | 3 | 5 |
| 21 | VIBE 1 | 23 | 5 |
| 22 | MARIMBA | 7 | 0 |
| 23 | KOTO | 2 | 7 |
| 24 | FLUTE 1 | 16 | 5 |
| 25 | ORCH-CHIME | 5 | 7 |
| 26 | TUB BELLS | 5 | 7 |
| 27 | STEEL DRUM | 15 | 5 |
| 28 | TIMPANI | 16 | 7 |
| 29 | REFS WHISL | 18 | 2 |
| 30 | VOICE 1 | 7 | 7 |
| 31 | TRAIN | 5 | 7 |
| 32 | TAKE OFF | 10 | 0 |

Use `dxconvey show voice rom1a.syx --slot N --sheet` to inspect the
feedback programmed in one voice. Algorithm references name the loop's
routing, not a voice's feedback amount. ROM1A is a plain DX7 32-voice bank,
format `0x09`. Reference lookups come from
`dxconvey/algorithms.py::ROM1A_VOICES`. The table lists names and two
parameters, not complete voice records. See Appendix C.

## Appendix C — the links

**Yamaha documentation (official)**

* [Yamaha manual library, DX7 family](https://usa.yamaha.com/support/manuals/index.html?c=music_production&k=dx7&l=en) — the DX7 Operating Manual (both the scanned and the text version used above), the DX7II FD/D Owner's Manual, the DX9 manual
* [DX7II FD/D Owner's Manual (PDF)](https://usa.yamaha.com/files/download/other_assets/7/320817/DX7IIE.PDF) — voice structure, the “almost exactly the same” statement
* [DX7 & DX9 Service Manual (PDF)](https://manuals.fdiskc.com/flat/Yamaha%20DX-7%20&%20DX-9%20Service%20Manual.pdf) — the OPS/EGS chip description: “the OPS permits combining the 6 operators in 32 different combinations… one of the 6 operators is able to feed the sine table output back to the input”
* [FM Legacy Converter User Guide (PDF)](https://download.yamaha.com/files/tcm:39-1223465) — a different target (MONTAGE/MODX), not a DX7 conversion specification

**Software implementations and data formats**

* [Dexed `source/msfa/fm_core.cc`](https://github.com/asb2m10/dexed/blob/master/source/msfa/fm_core.cc) — the `algorithms[32]` table this document's data is checked against
* [hexter `src/dx7_voice_render.c`](https://github.com/smbolton/hexter/blob/master/src/dx7_voice_render.c) — the same 32 algorithms written out by hand, one expression each
* [DX7 MIDI data format (D. Benson)](https://homepages.abdn.ac.uk/d.j.benson/pages/dx7/sysex-format.txt) and [Dexed's copy](https://github.com/asb2m10/dexed/blob/master/doc/sysex-format.txt) — the packed 128-byte voice layout used to read ROM1A

**Analysis of the hardware**

* [righto.com — how the DX7 algorithms are implemented in the OPS chip](http://www.righto.com/2021/12/yamaha-dx7-chip-reverse-engineering.html) — the algorithm ROM, the modulation buses, the feedback register, and a readable reproduction of the chart
* [righto.com — reverse-engineering the DX7 sound chip from die photos](http://www.righto.com/2021/11/reverse-engineering-yamaha-dx7.html) — the chip pipeline and the 32 algorithms in context

**Community documentation and discussions**

* [DX7 Owner's Manual, algorithms and feedback (transcribed)](https://kitchen.manualsonline.com/manuals/mfg/yamaha/dx7.html?p=29) — the algorithm chart of the printed manual and the carriers/modulators text; the feedback exception of algorithms 4 and 6 is on [the following page](https://kitchen.manualsonline.com/manuals/mfg/yamaha/dx7.html?p=30)
* [futur3soundz — “It's The Algorithm”](https://www.futur3soundz.com/da-blog/its-the-algorithm/) — the processing order (OP6 first), the single feedback path per algorithm and the two exceptions
* [tinyloops — DX7 algorithms](https://www.tinyloops.com/doc/yamaha_dx7/algorithms.html) and [algorithm building blocks](https://www.tinyloops.com/doc/yamaha_dx7/algorithm-building-blocks.html) — the block vocabulary, the 12 building blocks, feedback as a sawtooth generator
* [yamahadx9.com — DX9 algorithms](https://yamahadx9.com/DX9Algo.html), the [“Algorithms” gist](https://gist.github.com/bryc/e997954473940ad97a825da4e7a496fa) and the [Synth-DIY wiki on Yamaha FM chips](https://sdiy.info/wiki/Yamaha_FM_sound_chips) — the DX9 → DX7 algorithm mapping
* [DX7 voice data sheet for ROM1A slot 11 (E.PIANO 1)](https://github.com/probonopd/MiniDexed/discussions/990) — the independent parameter dump the decoding of Appendix B was checked against; the ROM1A dump itself comes from [dx7-synth-js](https://github.com/mmontag/dx7-synth-js) (`roms/ROM1A.SYX`)

**This repository**

* `dx7ii-sysex-format.md` — the byte level reference, including where the algorithm lives (offset 110)
* `dx7ii-to-dx7-conversion.md` — the conversion rules, and what the algorithm means for them
* `references.md` — the full list of sources used by the project, with the ones checked and rejected
* `tests/test_algorithms.py` — the checks behind the claims above: the routing against Dexed's table, the structure of every algorithm, and the diagrams

---

This file is generated: `python3 -m dxconvey docs algorithms`
rewrites it from `dxconvey/algorithms.py`; given a directory of dumps
(`--in DIR`) the same command adds how many voices of those dumps use each
algorithm. `tests/test_algorithms.py` fails when the file is out of date.
