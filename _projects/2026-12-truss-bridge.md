---
layout: project
title: Lightweight Pedestrian Truss Bridge
description: Design of a 12 m pin-jointed truss footbridge for an Ithaca gorge, sized for a factor of safety of 2 at minimum weight
technologies:
  - Python
  - NumPy
  - Matplotlib
featured: true
image: /assets/images/truss-bridge/00-hero.png
imagealt: Elevation of a six-panel Pratt truss, 12 m long and 2 m tall, with tension members in blue and compression members in red, on a pin support at left and a roller at right
---

<script src="https://cdn.jsdelivr.net/npm/mathjax@3/es5/tex-mml-chtml.js" async></script>

*ENGRD 2020, Fall 2026 · Chenxi Lin*

## Executive summary

The final design is a **six-panel Pratt truss, 2.0 m tall, built from 6061-T6 aluminum round tube**. Two identical trusses carry the deck, one on each side of the 2.0 m wide walkway.

| Requirement | Specification | This design |
|---|---|---|
| Span | 12 m | 12 m (6 panels at 2.0 m) |
| Truss height | 2.0 to 3.0 m | 2.0 m |
| Load | 30 kN total, uniform | 15 kN per truss, plus self-weight |
| Minimum factor of safety | 2.0 | **2.00** (top chord U2U3, buckling); every other member is higher |
| Maximum vertical deflection | 25 mm | **15.0 mm** at midspan (unit-load method) |
| Supports | Pin and roller | Pin at L0, roller at L6 |
| Rigid, planar, pin-jointed, symmetric | Required | m + r = 2j, full-rank equilibrium matrix, symmetric about midspan |
| **Mass** | Minimize | **32.4 kg per truss, 64.9 kg for both** |

The first sketch weighed 100.9 kg per truss. Four rounds of iteration brought it down to 32.4 kg, a 68% reduction. Most of the savings came from shortening the compression members, which are governed by buckling, and from switching to aluminum.

## Design objectives and assumptions

Objective: find the lightest truss that satisfies every requirement above, using members a fabricator could actually buy.

Assumptions I made, and why:

1. **Through truss with the deck on the bottom chord.** Floor beams span the 2.0 m between the two trusses and sit on the bottom-chord joints (L0 to L6), so the pedestrian load reaches each truss only at its joints. This is what makes the pin-jointed model valid: no member carries bending.
2. **Symmetric transverse load sharing.** The walkway is symmetric, so each truss carries half: 30 kN / 2 = 15 kN.
3. **Uniform load lumped by tributary length.** For 6 panels of 2.0 m, each interior bottom joint gets 15 kN / 6 = 2.50 kN and each end joint gets 1.25 kN (end-joint loads go straight into the supports).
4. **Self-weight.** Each member's weight $$\rho A L g$$ is split half-and-half to its two end joints. Because the weight depends on the sizes and the sizes depend on the forces, I iterated until the chosen sections stopped changing. Deck and floor-beam weight is not included, since the brief asks only for the truss members' weight.
5. **Buckling.** Members are pinned at both ends (K = 1, effective length = member length). Out-of-plane buckling of the top chord is prevented by lateral struts between the two top chords at every panel point, so the in-plane length governs.
6. **Factor of safety.** Every member's capacity must be at least 2 × its force under the full load (30 kN plus self-weight). Tension capacity is the yield load $$\sigma_y A$$. Compression capacity is the smaller of yield and buckling.
7. **Practical limits.** Following AISC guidance, slenderness is limited to L/r ≤ 200 for compression members and L/r ≤ 300 for tension members, so members are not floppy or prone to vibration.
8. **Deflection** is checked under the unfactored service load (live load plus self-weight), because the 25 mm limit is a serviceability check, not a strength check.

![Cross-section showing two trusses 2 m apart carrying a 1.25 kPa deck load, 15 kN to each, and an elevation showing the deck load lumped to bottom-chord panel points as 2.50 kN interior and 1.25 kN at the ends]({{ "/assets/images/truss-bridge/02-load-path.png" | relative_url }})

## Initial sketches and proposed geometry

I sketched the three classic parallel-chord trusses with the load on the bottom chord:

![Hand-drawn style sketches of Pratt, Howe and Warren trusses, each with downward loads at the bottom-chord joints]({{ "/assets/images/truss-bridge/01-initial-sketches.png" | relative_url }})

My reasoning before running any numbers:

- **Pratt:** under gravity load the long diagonals are in tension and the short verticals are in compression. Since buckling capacity scales with $$1/L^2$$, putting the *long* members in tension and the *short* members in compression should save material.
- **Howe:** the opposite arrangement. The long diagonals are in compression, so I expected it to be heavier.
- **Warren:** fewer members, but every other diagonal is a long compression member.

My first guess was a **4-panel Pratt, 3.0 m tall, in steel**. The intuition was that a deeper truss has smaller chord forces (chord force ≈ M / h). That turned out to be the wrong lever for this load, as the iterations below show.

## Analysis method

I wrote a small Python solver ([`truss.py`]({{ "/assets/files/truss-bridge/truss.py" | relative_url }}), [`design.py`]({{ "/assets/files/truss-bridge/design.py" | relative_url }})) so I could size and compare dozens of candidate trusses the same way:

1. **Member forces (method of joints, all joints at once).** Writing $$\sum F_x = 0$$ and $$\sum F_y = 0$$ at every joint gives 2j equations in m member forces and r = 3 reactions. For a statically determinate truss, m + r = 2j, so the system is square: $$[A]\{N, R\} = -\{P\}$$. If [A] is singular the truss is a mechanism, so the solver doubles as the rigidity check.
2. **Sizing.** For each member group, take the lightest tube in the catalog that meets the FoS and slenderness limits, recompute self-weight, and repeat until nothing changes.
3. **Deflection** by the unit-load method (below), cross-checked with an independent direct-stiffness solution.
4. **Search.** Repeat for every combination of topology (Pratt, Howe, Warren), panel count (4, 6, 8), height (2.0 to 3.0 m) and material (steel, aluminum).

Member capacity in compression uses Euler buckling for slender members and the Johnson parabola for stocky ones (where Euler would overpredict):

$$
P_{cr} =
\begin{cases}
\dfrac{\pi^2 E I}{L^2}, & \dfrac{L}{r} \ge C_c = \sqrt{\dfrac{2\pi^2E}{\sigma_y}} \\[2ex]
A\,\sigma_y\left[1 - \dfrac{\sigma_y}{4\pi^2E}\left(\dfrac{L}{r}\right)^2\right], & \dfrac{L}{r} < C_c
\end{cases}
\qquad
\text{FoS} = \frac{\text{capacity}}{|N|} \ge 2
$$

For 6061-T6, $$C_c$$ = 70. Every compression member in the final design has L/r > 118, so all of them are governed by elastic (Euler) buckling.

## Free-body diagrams

![Global free-body diagram of one truss showing nodal loads and reactions of 7.66 kN at each support, and joint free-body diagrams at L0, U1 and L3 with member forces]({{ "/assets/images/truss-bridge/03-free-body-diagrams.png" | relative_url }})

**Global equilibrium (one truss).** Total downward load = 15.00 kN live + 0.318 kN self-weight = 15.318 kN. By symmetry, $$A_y = G_y$$ = 15.318 / 2 = **7.66 kN**. With no horizontal load, $$\sum F_x = 0$$ gives **$$A_x$$ = 0**.

**Hand check at joint L0** (load 1.28 kN = 1.25 live + 0.03 self-weight):

$$
\sum F_y:\; 7.66 - 1.28 + N_{L0U1}\sin45^\circ = 0 \Rightarrow N_{L0U1} = -9.03\text{ kN (C)}
$$

$$
\sum F_x:\; N_{L0L1} + N_{L0U1}\cos45^\circ = 0 \Rightarrow N_{L0L1} = +6.38\text{ kN (T)}
$$

**Hand check by the method of sections** (live load only, so the numbers are clean). Cut through panel L2 to L3:

- Moments about U2 (x = 4 m) give the bottom chord: $$N_{L2L3} = [7.5(4) - 1.25(4) - 2.5(2)]/2.0 = 10.00$$ kN (T).
- Moments about L3 (x = 6 m) give the top chord: $$N_{U2U3} = -[7.5(6) - 1.25(6) - 2.5(4) - 2.5(2)]/2.0 = -11.25$$ kN (C).

The solver returns exactly 10.00 and −11.25 kN for live load alone. With self-weight added these become 10.21 and −11.49 kN, about 2% higher.

## Member-force analysis

![Member force diagram of the final truss with forces labeled in kN, tension in blue and compression in red]({{ "/assets/images/truss-bridge/04-member-forces.png" | relative_url }})

The pattern matches the Pratt intuition. The chords carry the bending moment (largest at midspan), the diagonals carry the shear in tension, and the interior verticals carry it in compression. The hip verticals L1U1 and L5U5 are hangers in tension that pick up the floor-beam load. The center vertical L3U3 carries almost nothing (only the self-weight of joint U3), but it can't be removed: it braces the top chord at U3 and keeps the truss rigid.

### Complete member table (final design, live + self-weight, one truss)

Positive N = tension. Capacity = yield load for tension members and buckling load for compression members.

| Member | Group | L (m) | N (kN) | T/C | Section | A (mm²) | σ (MPa) | L/r | Capacity (kN) | Governs | FoS |
|---|---|---|---|---|---|---|---|---|---|---|---|
| U1U2 | top chord | 2.000 | -10.21 | C | 2" x 0.125" | 475 | -21.5 | 119 | 23.00 | Euler buckling | 2.25 |
| U2U3 | top chord | 2.000 | -11.49 | C | 2" x 0.125" | 475 | -24.2 | 119 | 23.00 | Euler buckling | 2.00 |
| U3U4 | top chord | 2.000 | -11.49 | C | 2" x 0.125" | 475 | -24.2 | 119 | 23.00 | Euler buckling | 2.00 |
| U4U5 | top chord | 2.000 | -10.21 | C | 2" x 0.125" | 475 | -21.5 | 119 | 23.00 | Euler buckling | 2.25 |
| L0L1 | bottom chord | 2.000 | +6.38 | T | 1" x 0.065" | 123 | +51.8 | 238 | 34.00 | yield | 5.33 |
| L1L2 | bottom chord | 2.000 | +6.38 | T | 1" x 0.065" | 123 | +51.8 | 238 | 34.00 | yield | 5.33 |
| L2L3 | bottom chord | 2.000 | +10.21 | T | 1" x 0.065" | 123 | +82.9 | 238 | 34.00 | yield | 3.33 |
| L3L4 | bottom chord | 2.000 | +10.21 | T | 1" x 0.065" | 123 | +82.9 | 238 | 34.00 | yield | 3.33 |
| L4L5 | bottom chord | 2.000 | +6.38 | T | 1" x 0.065" | 123 | +51.8 | 238 | 34.00 | yield | 5.33 |
| L5L6 | bottom chord | 2.000 | +6.38 | T | 1" x 0.065" | 123 | +51.8 | 238 | 34.00 | yield | 5.33 |
| L0U1 | end post | 2.828 | -9.03 | C | 2.5" x 0.125" | 602 | -15.0 | 132 | 23.33 | Euler buckling | 2.58 |
| L6U5 | end post | 2.828 | -9.03 | C | 2.5" x 0.125" | 602 | -15.0 | 132 | 23.33 | Euler buckling | 2.58 |
| L1U1 | vertical | 2.000 | +2.51 | T | 1.25" x 0.065" | 156 | +16.1 | 188 | 43.09 | yield | 17.16 |
| L2U2 | vertical | 2.000 | -1.31 | C | 1.25" x 0.065" | 156 | -8.4 | 188 | 3.01 | Euler buckling | 2.30 |
| L3U3 | vertical | 2.000 | -0.03 | ≈0 | 1.25" x 0.065" | 156 | -0.2 | 188 | 3.01 | Euler buckling | 102.89 |
| L4U4 | vertical | 2.000 | -1.31 | C | 1.25" x 0.065" | 156 | -8.4 | 188 | 3.01 | Euler buckling | 2.30 |
| L5U5 | vertical | 2.000 | +2.51 | T | 1.25" x 0.065" | 156 | +16.1 | 188 | 43.09 | yield | 17.16 |
| U1L2 | diagonal | 2.828 | +5.41 | T | 1.25" x 0.065" | 156 | +34.7 | 265 | 43.09 | yield | 7.96 |
| U2L3 | diagonal | 2.828 | +1.80 | T | 1.25" x 0.065" | 156 | +11.6 | 265 | 43.09 | yield | 23.88 |
| L3U4 | diagonal | 2.828 | +1.80 | T | 1.25" x 0.065" | 156 | +11.6 | 265 | 43.09 | yield | 23.88 |
| L4U5 | diagonal | 2.828 | +5.41 | T | 1.25" x 0.065" | 156 | +34.7 | 265 | 43.09 | yield | 7.96 |

The top chord U2U3/U3U4 sets the design: it lands exactly on FoS = 2.00 in buckling. The bottom chord is the smallest tube in the catalog. A 3/4 in tube would still be strong enough (FoS ≈ 2.4), but its L/r of about 324 breaks the L/r ≤ 300 tension limit, so 1 in × 0.065 in is the practical minimum. The other members have FoS well above 2 for the same reason: they are sized by the smallest reasonable tube, not by their force.

![Bar chart of factor of safety for all 21 members, sorted. Compression members cluster between 2.0 and 2.6, and every bar is above the dashed required line at 2.0]({{ "/assets/images/truss-bridge/07-factor-of-safety.png" | relative_url }})

## Material and cross-section selection

**Cross-section: round hollow tube.** A truss member carries only axial force, so its area sets yield capacity and its second moment of area sets buckling capacity. A hollow circle puts material as far from the centroid as possible, giving the largest radius of gyration for the area. It also has the same I about every axis, so there is no weak axis for buckling. All tubes have a mid-wall-radius-to-thickness ratio of 9.5 or less, thick enough that local crumpling of the wall is not a concern at compressive stresses of 25 MPa or less. I restricted the choice to **stock sizes** (standard OD × wall combinations) so the design can actually be bought.

**Material: 6061-T6 aluminum over S355 structural steel.** I ran the full optimization in both materials. Aluminum came out 2.3× lighter for the same geometry (32.4 kg vs 73.6 kg per truss). Material indices explain why:

| Property / index | S355 steel | 6061-T6 aluminum | Governs |
|---|---|---|---|
| E (GPa) | 210 | 68.9 | |
| σ_y (MPa) | 355 | 276 | |
| ρ (kg/m³) | 7850 | 2700 | |
| Tension members: σ_y / ρ (kN·m/kg) | 45 | **102** | mass for a given yield load |
| Compression members: √E / ρ | 58 | **97** | mass for a given buckling load (tube scaled up in size) |
| Stiffness: E / ρ (MJ/kg) | 26.8 | 25.5 | deflection (a tie) |

Aluminum wins on both strength indices, and these govern almost every member. Steel is not better for stiffness per kilogram either, and deflection has plenty of margin anyway (15 mm vs 25 mm). Aluminum also doesn't rust, which matters over a wet gorge.

Trade-offs I accept: aluminum costs more per kilogram, and **welding 6061-T6 roughly halves its strength next to the weld**. The design therefore assumes **bolted gusset-plate connections**, which also match the pin-jointed model best.

### Final member schedule (one truss)

| Group | Members | Section (OD × wall) | A (mm²) | I (mm⁴) | r (mm) | Max \|N\| (kN) | Min FoS |
|---|---|---|---|---|---|---|---|
| Top chord (TC) | U1U2 to U4U5 | 2.000 in × 0.125 in (50.8 × 3.18 mm) | 475 | 135 300 | 16.9 | 11.49 C | 2.00 |
| End post (EP) | L0U1, L6U5 | 2.500 in × 0.125 in (63.5 × 3.18 mm) | 602 | 274 500 | 21.4 | 9.03 C | 2.58 |
| Bottom chord (BC) | L0L1 to L5L6 | 1.000 in × 0.065 in (25.4 × 1.65 mm) | 123 | 8 730 | 8.4 | 10.21 T | 3.33 |
| Vertical (V) | L1U1 to L5U5 | 1.250 in × 0.065 in (31.8 × 1.65 mm) | 156 | 17 730 | 10.7 | 1.31 C / 2.51 T | 2.30 |
| Diagonal (D) | U1L2, U2L3, L3U4, L4U5 | 1.250 in × 0.065 in (31.8 × 1.65 mm) | 156 | 17 730 | 10.7 | 5.41 T | 7.96 |

**Sample stress calculations:**

- *Bottom chord L2L3 (tension):* $$\sigma = N/A = 10{,}210\text{ N} / 123.2\text{ mm}^2 = 82.9\text{ MPa}$$, so FoS = 276 / 82.9 = **3.33**.
- *Top chord U2U3 (compression):* L/r = 2000 / 16.88 = 118.5 > C_c = 70, so Euler applies. $$P_{cr} = \pi^2 (68.9\times10^9)(1.353\times10^{-7}) / 2.0^2 = 23.0\text{ kN}$$, and FoS = 23.0 / 11.49 = **2.00**. The compressive stress is only 24 MPa. This member is limited by stability, not strength, which is why a stiff, thin-walled tube is the right shape.
- *End post L0U1 (compression):* $$P_{cr} = \pi^2 (68.9\times10^9)(2.745\times10^{-7}) / 2.828^2 = 23.3\text{ kN}$$, and FoS = 23.3 / 9.03 = **2.58**.

## Vertical deflection: unit-load (virtual work) method

The unit-load method follows from virtual work. Apply a *virtual* 1 kN downward load at the point and in the direction where you want the deflection (joint L3, midspan), and find the member forces it causes, **n**. While the *real* loads deform the truss, the virtual load does external work 1 × δ. Each member does internal virtual work n × (elongation) = n × NL/(AE). Setting the two equal:

$$
1\cdot\delta_{L3} = \sum_{i=1}^{m} \frac{N_i\, n_i\, L_i}{A_i\, E}
$$

where N comes from the real loads (live + self-weight) and n from the unit load. Since this truss is statically determinate, n comes from the same joint-equilibrium solve as N.

![Virtual member forces n from a 1 kN downward load at L3, ranging from -1.5 in the central top chord to +1.0 in the central bottom chord]({{ "/assets/images/truss-bridge/05-unit-load-forces.png" | relative_url }})

The hip verticals L1U1 and L5U5 and the center vertical L3U3 have n = 0, so they contribute nothing to midspan deflection. The two central bottom-chord members contribute about a third of the total, because they combine a large N, n = 1, and the smallest area.

### Unit-load table (E = 68.9 GPa)

| Member | N (kN) | n (–) | L (m) | A (mm²) | N·n·L/(A·E) (mm) |
|---|---|---|---|---|---|
| U1U2 | -10.211 | -1.000 | 2.000 | 475.0 | 0.624 |
| U2U3 | -11.487 | -1.500 | 2.000 | 475.0 | 1.053 |
| U3U4 | -11.487 | -1.500 | 2.000 | 475.0 | 1.053 |
| U4U5 | -10.211 | -1.000 | 2.000 | 475.0 | 0.624 |
| L0L1 | +6.383 | +0.500 | 2.000 | 123.2 | 0.752 |
| L1L2 | +6.383 | +0.500 | 2.000 | 123.2 | 0.752 |
| L2L3 | +10.211 | +1.000 | 2.000 | 123.2 | 2.406 |
| L3L4 | +10.211 | +1.000 | 2.000 | 123.2 | 2.406 |
| L4L5 | +6.383 | +0.500 | 2.000 | 123.2 | 0.752 |
| L5L6 | +6.383 | +0.500 | 2.000 | 123.2 | 0.752 |
| L0U1 | -9.027 | -0.707 | 2.828 | 601.7 | 0.435 |
| L6U5 | -9.027 | -0.707 | 2.828 | 601.7 | 0.435 |
| L1U1 | +2.511 | +0.000 | 2.000 | 156.1 | 0.000 |
| L2U2 | -1.311 | -0.500 | 2.000 | 156.1 | 0.122 |
| L3U3 | -0.029 | +0.000 | 2.000 | 156.1 | -0.000 |
| L4U4 | -1.311 | -0.500 | 2.000 | 156.1 | 0.122 |
| L5U5 | +2.511 | +0.000 | 2.000 | 156.1 | 0.000 |
| U1L2 | +5.413 | +0.707 | 2.828 | 156.1 | 1.006 |
| U2L3 | +1.804 | +0.707 | 2.828 | 156.1 | 0.335 |
| L3U4 | +1.804 | +0.707 | 2.828 | 156.1 | 0.335 |
| L4U5 | +5.413 | +0.707 | 2.828 | 156.1 | 1.006 |
| **Σ** | | | | | **14.97** |

$$
\boxed{\delta_{L3} = 14.97\text{ mm} \le 25\text{ mm}} \qquad (60\%\text{ of the limit})
$$

**Independent check.** I also assembled the global stiffness matrix (direct stiffness method) and solved $$[K]\{u\} = \{P\}$$. It gives 14.97 mm at L3 (agreement to 10⁻¹² mm). The largest vertical displacement anywhere is 14.98 mm at U3, slightly more than L3 because the center vertical shortens a tiny bit.

![Deflected shape of the truss, exaggerated 40 times, sagging symmetrically with a maximum of 15.0 mm at midspan]({{ "/assets/images/truss-bridge/06-deflected-shape.png" | relative_url }})

## Total structural mass

$$
m = \sum_i \rho\, A_i\, L_i
$$

| Group | Count | Length each (m) | A (mm²) | Mass (kg) |
|---|---|---|---|---|
| Top chord | 4 | 2.000 | 475.0 | 10.26 |
| End posts | 2 | 2.828 | 601.7 | 9.19 |
| Bottom chord | 6 | 2.000 | 123.2 | 3.99 |
| Verticals | 5 | 2.000 | 156.1 | 4.22 |
| Diagonals | 4 | 2.828 | 156.1 | 4.77 |
| **One truss** | **21** | | | **32.43** |
| **Both trusses** | **42** | | | **64.85** |

Self-weight of one truss = 32.43 × 9.81 = **318 N**, only 2.1% of the 15 kN pedestrian load it carries. The structure supports about **47 times its own weight**. This total covers the truss members only; gusset plates and bolts would typically add 10 to 15%.

## Comparison of design iterations

Every design below was fully sized the same way (FoS ≥ 2 with self-weight, slenderness limits, stock tubes, 5 member groups) so the masses compare directly.

![Left: bar chart of the four iterations, mass falling from 100.9 to 80.5 to 73.6 to 32.4 kg. Right: mass versus height for six-panel Pratt, Howe and Warren trusses in aluminum; Pratt is lowest at every height and all three get heavier as height increases]({{ "/assets/images/truss-bridge/08-iterations.png" | relative_url }})

| Iteration | Change | Geometry | Material | Mass / truss | δ midspan | What I learned |
|---|---|---|---|---|---|---|
| 1 | Initial sketch | Pratt, 4 panels, h = 3.0 m | S355 | 100.9 kg | 2.5 mm | Deflection margin is huge. Strength and buckling, not stiffness, drive the mass. |
| 2 | Lower height | Pratt, 4 panels, h = 2.0 m | S355 | 80.5 kg | 4.7 mm | Chord forces go up, but end posts and verticals get shorter, so buckling capacity rises (∝ 1/L²). Shorter wins. |
| 3 | More panels | Pratt, 6 panels, h = 2.0 m | S355 | 73.6 kg | 6.2 mm | 3 m top-chord panels need a heavy tube to resist buckling. 2 m panels let the top chord drop from 60.3 to 42.4 mm OD. |
| 4 | Change material | Pratt, 6 panels, h = 2.0 m | 6061-T6 | **32.4 kg** | 15.0 mm | Aluminum's strength-to-weight advantage cuts the mass by 56%. Deflection rises but stays well under 25 mm. |

**Why a shallower truss is lighter here.** I expected the opposite. Chord force does fall with height: at h = 3.0 m the top-chord force drops from 11.5 to 7.8 kN. But no lighter stock tube can carry even 7.8 kN with FoS 2 over 2 m, so the top chord doesn't get lighter. Meanwhile every web member gets longer, and the compression ones (end posts, interior verticals) must jump to bigger tubes to avoid buckling. The aluminum Pratt grows from 32.4 kg at h = 2.0 m to 55.0 kg at h = 3.0 m.

**Why 6 panels.** With 4 panels, the 3 m top-chord segments need a 3 in tube to resist buckling (37.2 kg). With 8 panels, there are more members, and each is already at a near-minimum size, so the extra pieces add mass (40.3 kg). Six panels is the sweet spot, and it also gives tidy 45° diagonals.

**Why Pratt.** In aluminum with 6 panels, the Pratt is the lightest of the three at every height in the sweep, and it gives the lightest design overall. The Howe puts its long diagonals in compression. The Warren has fewer members, but half of its long diagonals are in compression. (The Howe does edge out the Pratt in a few other combinations, such as 4 panels at 3.0 m. Those are all heavier than the final design.)

**Full search (one truss, kg; lightest per material in bold):**

| Topology | Panels | Al, h = 2.0 m | Al, 2.5 m | Al, 3.0 m | Steel, 2.0 m | Steel, 2.5 m | Steel, 3.0 m |
|---|---|---|---|---|---|---|---|
| Pratt | 4 | 37.2 | 42.7 | 52.5 | 80.5 | 89.0 | 100.9 |
| Pratt | 6 | **32.4** | 37.6 | 55.0 | 73.6 | 90.7 | 111.1 |
| Pratt | 8 | 40.3 | 50.3 | 60.6 | 81.1 | 101.0 | 124.2 |
| Howe | 4 | 42.7 | 45.3 | 49.1 | 79.6 | 86.6 | 108.6 |
| Howe | 6 | 41.3 | 49.6 | 56.8 | **72.3** | 90.4 | 113.0 |
| Howe | 8 | 46.0 | 57.7 | 64.9 | 80.1 | 100.3 | 135.5 |
| Warren | 4 | 45.8 | 48.6 | 56.4 | 84.5 | 97.9 | 116.5 |
| Warren | 6 | 50.8 | 60.1 | 67.7 | 75.2 | 95.7 | 118.0 |
| Warren | 8 | 54.4 | 71.0 | 94.2 | 87.6 | 111.1 | 140.8 |

(In steel the 6-panel Howe narrowly beats the Pratt, because the smallest steel tubes are relatively heavy, so minimum sizes govern most members either way.)

**Grouping check.** Sizing all 21 members individually instead of in 5 groups saves only 0.36 kg (32.07 vs 32.43 kg, 1%). I kept the 5 groups: five tube sizes are far easier to order, cut and assemble than eleven.

## Final design

![Dimensioned engineering drawing of the final truss: 12 000 mm span in six 2000 mm panels, 2000 mm height, 45 degree diagonals, pin at L0 and roller at L6, with a section schedule table and a total mass of 32.4 kg per truss]({{ "/assets/images/truss-bridge/09-engineering-drawing.png" | relative_url }})

- **Configuration:** Pratt through truss, 6 panels at 2.000 m, height 2.000 m, inclined end posts, two identical trusses 2.0 m apart.
- **Material:** 6061-T6 aluminum round tube, bolted gusset-plate joints.
- **Sections:** TC 2 in × 0.125 in · EP 2.5 in × 0.125 in · BC 1 in × 0.065 in · V and D 1.25 in × 0.065 in.
- **Performance:** minimum FoS 2.00 (all members ≥ 2.0), midspan deflection 15.0 mm (limit 25 mm), reactions 7.66 kN per support per truss.
- **Mass:** 32.4 kg per truss, **64.9 kg for the structure**.

## Engineering recommendations

1. **Check partial (half-span) loading before building.** The brief specifies a uniform load, but on a real footbridge a crowd can stand on just one half. I re-ran the final design with the same deck pressure on only the left or right half. Two center diagonals (U2L3, L3U4) flip from tension to compression (−0.85 kN), and verticals L2U2 and L4U4 reach −1.94 kN. Their 1.25 in × 0.065 in tubes would buckle. The fix:

   | Member | Spec design | Upgrade for half-span loading |
   |---|---|---|
   | U2L3, L3U4 | 1.25 in × 0.065 in | 1.75 in × 0.125 in |
   | L2U2, L4U4 | 1.25 in × 0.065 in | 1.5 in × 0.065 in |
   | U2U3, U3U4 | 2 in × 0.125 in | 2.5 in × 0.125 in (the heavier web adds self-weight, and these were at exactly FoS 2.00) |

   This raises the mass to **38.1 kg per truss (+5.6 kg, +17%)**. For an actual public bridge, I recommend the upgraded version.

2. **Headroom versus height.** At h = 2.0 m, overhead lateral struts would give only about 1.9 m of clearance. Two options: (a) raise the truss to 2.5 m (aluminum Pratt-6: 37.6 kg per truss, +16%), or (b) use a *pony truss* with no overhead bracing, bracing the top chord with U-frames (floor beam + verticals). Option (b) would need its own out-of-plane buckling check for the top chord.
3. **Connections.** Use bolted gussets, not welds, to keep the full T6 strength. Detail the joints so member centerlines meet at one point, as the pin-joint model assumes.
4. **Things outside this analysis** that a final design must cover: deck and floor-beam design and their weight, wind and lateral loads, vibration (pedestrian bridges usually need a vertical natural frequency above about 3 Hz), and fatigue of aluminum connections.
5. **The design load is light.** 30 kN over 24 m² is 1.25 kPa. Pedestrian-bridge codes such as the AASHTO LRFD Guide Specifications use around 4.3 kPa (90 psf). The method and code here scale directly if the load is raised.

## Code

All numbers and figures on this page come from three short Python files, so changing any input regenerates the whole study:
[`truss.py`]({{ "/assets/files/truss-bridge/truss.py" | relative_url }}) (geometry, joint equilibrium, stiffness method, buckling) ·
[`design.py`]({{ "/assets/files/truss-bridge/design.py" | relative_url }}) (self-weight iteration, sizing, unit-load deflection) ·
[`make_all.py`]({{ "/assets/files/truss-bridge/make_all.py" | relative_url }}) (iteration study and figures).

The core of the unit-load calculation:

```python
def unit_load_deflection(nodes, members, supports, N, A_e, E, node):
    """delta = sum(N n L / (A E)) with n from a 1 N downward load at `node`."""
    Pu = np.zeros_like(nodes)
    Pu[node, 1] = -1.0
    n_u, _ = solve_forces(nodes, members, supports, Pu)   # virtual member forces
    Ls, _ = geom(nodes, members)
    terms = N * n_u * Ls / (A_e * E)
    return terms.sum(), n_u, terms
```
