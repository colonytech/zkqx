# zkqx mark primitive

the zkqx mark is drawn exactly in arcs and straight cuts from the mathematics of the repository.

## construction

- three discs of radius `r = 377/(2 + √2) = 110.421` stand on an equilateral triangle of side `√2 r = 156.158`
- with centre distance `√2 r`, every pair of rims meets at a right angle, since `r² + r² = (√2 r)²`
- the ink is the region covered an odd number of times, `w ⊕ b_next ⊕ prev`, the three single regions and the triple intersection
- those four regions are drawn as four disjoint arc triangles, each edge an arc of one of the three circles, so the fill rule and the drawing agree
- the ink spans `s + 2r = 377` across and `1.5 ρ + 2r = 356.0` down, with circumradius `ρ = s/√3`, and its box centres on `(256, 256)`

## readings

- the top disc is the wire sample `w`, the lower left disc the updated receiver bit `b_next` and the lower right disc the previous parity difference `prev`
- the figure is the truth table of recover: a region is inked exactly when its inputs hold an odd number of ones

## frame

- viewbox `0 0 512 512`, one `<path id="mark">` with `fill-rule="evenodd"`, fill `#000000` in `assets/mark.svg` and `#ffffff` in `assets/mark-dark.svg`
- ink box `377 x 356`, centred on `(256, 256)`
- 4 closed subpaths in lowercase relative commands

## checks

- resvg renders the mark at 512, 64 and 32 px on `#ffffff` and `#000000`
- evenodd and nonzero renders match pixel for pixel
- the dark file differs from the light file in its fill value alone
