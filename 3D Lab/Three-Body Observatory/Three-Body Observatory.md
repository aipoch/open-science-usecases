Swap two stars’ initial vertical velocities and let gravity do the rest. In this simulation, the gold and red stars finish 7.25 times farther apart in one run than in the other. You can switch between the runs at the same instant, measure the gap and trace each measurement back to a row of numerical data.

## Research question

Can the initial conditions recorded in the source of [Doron-Arad and Mossel’s preprint](https://arxiv.org/abs/2612.22767v1) reproduce the trajectories in its first two figures? The observatory tests that question with five planar Newtonian integrations.

## Data and approach

We used the authors’ version 1 TeX source to recover the initial conditions. The simulation evolves dimensionless point masses with Newton’s inverse-square law, G = 1 and no gravitational softening. Every reported separation is the Euclidean distance between the centers of bodies 1 and 2.

| Input | What changes | Check |
|---|---|---|
| Figure 1, A and B | Vertical velocities of 0.83 and 0.43 exchange places | Independent RK45 integration |
| Figure 1, C and D | The central mass increases from 33/32 to 35/32 | Kepler ellipse for the symmetric pair |
| Figure 2 | The aligned state at zero time is evolved backward to −21.9 | RK45 and the numbered drawing samples |

## Recorded findings

### The same clock reveals two very different gaps

Select A, jump to the last sample and turn on **Measure**. Switch to B without moving the clock. In A the gold star starts with the larger upward velocity. In B the red star does. This reverses the sign of their relative vertical velocity and changes how the three bodies deflect each other during their first approach.

| Example | Model time | Gold–red distance |
|---|---:|---:|
| A | 5.375 | 2.362470 |
| B | 5.375 | 0.326049 |
| C | 5.375 | 1.265086 |
| D | 5.375 | 0.828952 |
| Figure 2 | 0 | 0.340000 |

### A second experiment changes the mass

Switch between C and D in **Top view**. The outer pair stays centrally symmetric about the violet body. A heavier center shortens the orbital period and changes which part of the ellipse the stars reach at the common endpoint.

## What the evidence shows

We inferred the Figure 1 duration from the steady drift of the third body in C and D. A common rotation and scale allowed comparison with 157 illustrated frames per panel. The largest coordinate discrepancy was under 0.136 PDF points. In the numerical cross-check, the largest coordinate difference against RK45 or the Kepler solution was below 2.5 × 10⁻¹⁰ model units at 8,193 sampled times per example.

## Assumptions and limits

The chosen endpoint of 5.375 and drawing transform are estimates. Figure 2 uses a variable clock. We fitted the times of the 342 numbered samples and kept the separate alignment poster at zero time. Its final gap comes directly from the specified alignment. The three-dimensional camera, apparent star sizes and glowing surfaces are visual aids. The physical orbits stay in a plane.

The experiment reproduces five finite examples. It leaves the general three-body problem and the proof of the paper’s worst-case complexity theorem outside its scope.

## Sources and research materials

Ilan Doron-Arad and Elchanan Mossel, [The Three-Body Problem is Computationally Hard](https://arxiv.org/pdf/2612.22767v1), Figures 1 and 2, and the [versioned source archive](https://arxiv.org/src/2612.22767v1). The research session includes the executed notebook, scripts, coordinate tables, comparison plots, source hashes and numerical audit. Open **Evidence** to inspect the results or save a table.
