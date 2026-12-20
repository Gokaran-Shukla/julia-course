---
title: "Capstone: Molecular Dynamics"
part: Part VI · Capstones and Practice
focus: ★★★ Essential
time: 14 h
summary: A complete scientific simulation built from the whole course — molecular dynamics of a Lennard-Jones fluid. Reduced units; data layout and types; periodic boundaries and the minimum-image convention; a truncated and shifted pair potential; forces with Newton's third law; cell lists for O(N) force evaluation; velocity Verlet and a thermostat; measuring temperature, pressure (virial), energy conservation, the radial distribution function and the diffusion coefficient; validation and performance work. Project: a 3D Lennard-Jones liquid with equilibration, an energy-conserving production run, g(r), mean squared displacement and timing of the naive and cell-list force loops.
---

This capstone puts the course to work on one of the classic computations of physics and chemistry: **molecular dynamics** (MD), which integrates Newton's equations for many interacting particles and extracts thermodynamic and structural properties from the trajectories. You'll use composite types (Module 7), generic and fast code (Modules 10, 15, 16), the Verlet integrator (Module 21), statistics with error bars (Module 22) and careful validation throughout. The code is short enough to read in one sitting and fast enough to simulate hundreds of particles for thousands of steps in a few seconds.

## 27.1 The model and its units

Atoms of a noble gas such as argon interact through the **Lennard-Jones** potential

V(r) = 4ε[(σ/r)¹² − (σ/r)⁶],

a steep repulsion at short range and a van der Waals attraction ∝ r⁻⁶ at long range, with a minimum of depth −ε at r = 2^(1/6)σ ≈ 1.12σ. We use **reduced units**: lengths in σ, energies in ε, masses in m, so that time is in units of σ√(m/ε) (about 2 ps for argon) and temperature in ε/k_B (about 120 K). Then V(r) = 4(r⁻¹² − r⁻⁶) with no parameters, and results apply to any LJ substance by rescaling.

The potential is cut off at r_c = 2.5 (where it is about 1.6 % of the well depth) and **shifted** so that it is continuous at the cutoff: V_s(r) = V(r) − V(r_c) for r < r_c, 0 beyond. Cutting off saves work, because each particle then interacts with tens of neighbours instead of all N−1 particles; shifting avoids an energy jump every time a pair crosses r_c, which would ruin energy conservation.

```julia
lj(r) = 4 * (r^-12 - r^-6)
const RC = 2.5
lj_shifted(r) = r < RC ? lj(r) - lj(RC) : 0.0
force_mag(r) = r < RC ? 24 * (2r^-13 - r^-7) : 0.0          # -dV/dr
println("minimum at r = ", round(2^(1/6); digits=4), ", V = ", lj(2^(1/6)))
println("V(2.5) = ", round(lj(2.5); digits=5), " (", round(100 * abs(lj(2.5)); digits=2), " % of the well depth)")
for r in (0.95, 1.0, 1.12, 1.5, 2.0, 2.49, 2.6)
    println("r = ", rpad(r, 5), " V = ", rpad(round(lj(r); digits=4), 9), " V_shifted = ", rpad(round(lj_shifted(r); digits=4), 9),
            " F = ", round(force_mag(r); digits=4))
end
# check the force against a numerical derivative of the potential
r = 1.3; h = 1e-6
println("F(1.3) = ", force_mag(r), "   −dV/dr ≈ ", -(lj(r + h) - lj(r - h)) / 2h)
```

## 27.2 Data layout and periodic boundaries

To simulate a small piece of bulk liquid without walls, the particles live in a cubic box of side L with **periodic boundary conditions**: a particle leaving through one face re-enters through the opposite face, and each particle interacts with the **nearest periodic image** of every other particle (the **minimum-image convention**, valid when r_c ≤ L/2).

Positions are stored in a 3×N matrix, one column per particle, so that the three coordinates of a particle are adjacent in memory (Module 16) and a column view `@view x[:, i]` costs nothing. Each displacement component is wrapped into [−L/2, L/2):

```julia
minimg(d, L) = d - L * round(d / L)                 # nearest periodic image of a displacement
wrap(x, L) = x - L * floor(x / L)                   # a coordinate back into [0, L)
L = 10.0
for d in (0.3, 4.9, 5.1, -7.0, 12.0)
    println("displacement ", rpad(d, 5), " → minimum image ", minimg(d, L))
end
println("coordinate 10.4 wraps to ", wrap(10.4, L), ", -0.5 to ", wrap(-0.5, L))
x = [0.5 9.8; 5.0 5.0; 5.0 5.0]                     # two particles near opposite faces
dx = minimg.(x[:, 2] - x[:, 1], L)
println("their separation is ", round(sqrt(sum(abs2, dx)); digits=3), " across the boundary, not ", x[1, 2] - x[1, 1])
```

`round(d / L)` counts how many box lengths to subtract, which also handles displacements larger than L (useful when positions are not wrapped every step). We keep **unwrapped** positions for measuring diffusion and wrap only when needed.

## 27.3 Forces: the naive loop

The total force on each particle is the sum over all pairs within the cutoff. Newton's third law (the force of j on i is minus that of i on j) halves the work: loop over pairs i < j once and update both particles. We also accumulate the potential energy and the **virial** W = Σ r_ij·F_ij, needed for the pressure.

```julia
function forces_naive!(f, x, L; rc=2.5)
    N = size(x, 2)
    fill!(f, 0.0)
    rc2 = rc^2
    ecut = 4 * (rc^-12 - rc^-6)
    epot = 0.0; vir = 0.0
    @inbounds for i in 1:N-1
        xi, yi, zi = x[1, i], x[2, i], x[3, i]
        for j in i+1:N
            dx = xi - x[1, j]; dx -= L * round(dx / L)
            dy = yi - x[2, j]; dy -= L * round(dy / L)
            dz = zi - x[3, j]; dz -= L * round(dz / L)
            r2 = dx^2 + dy^2 + dz^2
            r2 >= rc2 && continue
            ir2 = 1 / r2; ir6 = ir2^3
            fr = 24 * ir6 * (2ir6 - 1) * ir2         # |F|/r, so that F_vec = fr * (dx, dy, dz)
            f[1, i] += fr * dx; f[2, i] += fr * dy; f[3, i] += fr * dz
            f[1, j] -= fr * dx; f[2, j] -= fr * dy; f[3, j] -= fr * dz
            epot += 4 * ir6 * (ir6 - 1) - ecut
            vir += fr * r2                            # r · F
        end
    end
    return epot, vir
end
# two particles at distance 1.2 along x in a large box
x = [1.0 2.2; 1.0 1.0; 1.0 1.0]; f = zeros(3, 2)
e, w = forces_naive!(f, x, 10.0)
println("forces: ", f[:, 1], "  ", f[:, 2], "   sum: ", sum(f; dims=2)[:])
println("energy: ", e, "  (shifted LJ at 1.2: ", 4 * (1.2^-12 - 1.2^-6) - 4 * (2.5^-12 - 2.5^-6), ")")
```

Working with r² and avoiding `sqrt` and `^` with non-integer exponents in the inner loop is a classic optimisation: the LJ force needs only even powers of 1/r. The loop is O(N²), which is fine for a few hundred particles but not for 10⁵.

## 27.4 Cell lists: O(N) forces

Divide the box into cells of side at least r_c. A particle can only interact with particles in its own cell and the 26 neighbouring cells, so each particle is compared with a bounded number of others and the cost becomes O(N). The cells are stored compactly as **linked lists in arrays**: `head[c]` is the first particle in cell c, and `next[i]` the next particle after i in the same cell (0 ends the list). Building the lists takes one pass over the particles.

```julia
function build_cells!(head, next, x, L, nc)
    fill!(head, 0)
    @inbounds for i in axes(x, 2)
        cx = mod(floor(Int, x[1, i] / L * nc), nc)    # cell coordinates 0..nc-1, robust to unwrapped positions
        cy = mod(floor(Int, x[2, i] / L * nc), nc)
        cz = mod(floor(Int, x[3, i] / L * nc), nc)
        c = 1 + cx + nc * (cy + nc * cz)
        next[i] = head[c]                              # push i onto the front of cell c's list
        head[c] = i
    end
end
N, L = 500, 10.0
x = L .* rand(3, N)
nc = floor(Int, L / 2.5)                               # 4 cells per side, each 2.5 wide
head = zeros(Int, nc^3); next = zeros(Int, N)
build_cells!(head, next, x, L, nc)
counts = zeros(Int, nc^3)
for c in 1:nc^3
    i = head[c]
    while i != 0
        counts[c] += 1; i = next[i]
    end
end
println(nc^3, " cells, particles per cell: min ", minimum(counts), ", mean ", sum(counts) / nc^3, ", max ", maximum(counts),
        "; total ", sum(counts))
```

The force loop then visits, for every cell, the particles in the cell and its neighbours. To use Newton's third law with cells, either visit only half of the 26 neighbour cells, or (simpler and still O(N)) visit all neighbours and keep only pairs with j > i. The project uses the second approach.

:::quiz single
You double the number of particles at fixed density. By roughly what factor does the cost of one force evaluation grow with the naive pair loop, and with cell lists?
- [ ] 2 and 2
- [x] 4 and 2
- [ ] 4 and 4
- [ ] 2 and 1
> The naive loop visits N(N−1)/2 pairs: doubling N quadruples the work. With cell lists at fixed density, each particle has a fixed average number of neighbours to check, so the work is proportional to N and doubles. Cell lists pay off once N is above a few hundred; below that, the overhead of building the lists can make the naive loop faster.
:::

## 27.5 Integration, temperature and the thermostat

**Velocity Verlet** (Module 21) advances positions and velocities with one force evaluation per step and conserves energy well over long runs. The **temperature** follows from equipartition: (3N − 3)/2 · T = Σ ½v² (the 3 subtracted degrees of freedom are the fixed centre-of-mass momentum, which we set to zero).

To prepare the system at a target temperature, an **equilibration** phase uses a thermostat. The simplest is **velocity rescaling**: every few steps multiply all velocities by √(T_target/T). It doesn't generate the correct canonical fluctuations, so we use it only to reach the target and then switch it off: the **production** run is plain NVE (constant energy) dynamics, in which energy conservation is a stringent check of the code. For a properly canonical simulation, use a Langevin or Nosé–Hoover thermostat or the Bussi–Donadio–Parrinello stochastic velocity rescaling.

```julia
using Random
function init_lattice(nside, ρ)                    # simple cubic lattice, nside³ particles at density ρ
    N = nside^3; L = (N / ρ)^(1/3); a = L / nside
    x = zeros(3, N); k = 0
    for i in 0:nside-1, j in 0:nside-1, l in 0:nside-1
        k += 1; x[:, k] .= a .* (i + 0.5, j + 0.5, l + 0.5)
    end
    return x, L
end
function init_velocities(N, T, rng)
    v = randn(rng, 3, N)
    v .-= sum(v; dims=2) ./ N                          # zero total momentum
    v .*= sqrt(T / temperature(v))                     # exact initial temperature
    return v
end
temperature(v) = sum(abs2, v) / (3 * size(v, 2) - 3)
x, L = init_lattice(5, 0.6)
v = init_velocities(size(x, 2), 1.5, Xoshiro(1))
println("N = ", size(x, 2), ", L = ", round(L; digits=3), ", T = ", temperature(v), ", total momentum ≈ ", round.(sum(v; dims=2)[:]; sigdigits=2))
```

## 27.6 Measurements

- **Pressure** from the virial theorem: P = ρT + W/(3V), with W = Σ_{pairs} r_ij·F_ij accumulated in the force loop.
- **Radial distribution function** g(r): the density of particles at distance r from a given particle, relative to an ideal gas. Histogram all pair distances in shells [r, r + Δr), and divide by the ideal-gas count ρ·(4π/3)((r+Δr)³ − r³) per particle. Peaks mark the neighbour shells of the liquid.
- **Mean squared displacement** MSD(t) = ⟨|r(t) − r(0)|²⟩ from *unwrapped* positions. In a liquid, after a short ballistic regime it grows linearly, and the **Einstein relation** MSD(t) ≈ 6Dt gives the self-diffusion coefficient D.

Every measurement from a finite run has a statistical error, estimated by binning (Module 22).

:::quiz multi
Which practices make an MD simulation trustworthy? (Select all that apply.)
- [x] checking that the total energy is conserved in an NVE run, and that the drift shrinks as the time step is reduced
- [x] discarding the equilibration phase before measuring averages
- [ ] keeping the velocity-rescaling thermostat on during production to keep T exactly constant
- [x] checking forces against a numerical derivative of the energy
- [x] reporting averages with error bars from a binning analysis
> Energy conservation tests the force and integrator together; the force–energy consistency check catches sign and factor errors. Equilibration transients bias averages. Velocity rescaling suppresses the physical temperature fluctuations and is not a correct canonical ensemble, so it is for preparation only. Correlated MD samples need binning for honest errors.
:::

## Exercises

:::exercise Total energy of a periodic configuration
Write `lj_energy(x, L; rc=2.5)` that returns the total shifted Lennard-Jones energy Σ_{i<j} [V(r_ij) − V(r_c)] over pairs with r_ij < rc, using the minimum-image convention in a cubic box of side `L`. `x` is a 3×N matrix of positions (possibly outside [0, L)). Assume `rc ≤ L/2`.

```julia starter
function lj_energy(x, L; rc=2.5)
    e = 0.0
    N = size(x, 2)
    for i in 1:N-1, j in i+1:N
        r = sqrt(sum(abs2, x[:, i] - x[:, j]))
        e += 4 * (r^-12 - r^-6)
    end
    return e
end
```

```julia solution
function lj_energy(x, L; rc=2.5)
    N = size(x, 2)
    ecut = 4 * (rc^-12 - rc^-6)
    e = 0.0
    @inbounds for i in 1:N-1, j in i+1:N
        r2 = 0.0
        for k in 1:3
            d = x[k, i] - x[k, j]
            d -= L * round(d / L)                  # minimum image
            r2 += d^2
        end
        if r2 < rc^2
            ir6 = 1 / r2^3
            e += 4 * (ir6^2 - ir6) - ecut
        end
    end
    return e
end
```

```julia tests
x = [1.0 2.2; 1.0 1.0; 1.0 1.0]
ecut = 4 * (2.5^-12 - 2.5^-6)
@check_close lj_energy(x, 10.0) 4 * (1.2^-12 - 1.2^-6) - ecut tol=1e-12
xp = [0.4 9.4; 5.0 5.0; 5.0 5.0]                        # 1.0 apart across the boundary
@check_close lj_energy(xp, 10.0) -ecut tol=1e-12          # V(1) = 0, so only the shift remains
@check lj_energy([0.0 3.0; 0.0 0.0; 0.0 0.0], 10.0) == 0.0 # beyond the cutoff
xs = xp .+ [10.0, -20.0, 30.0]                            # shifting by whole box lengths changes nothing
@check_close lj_energy(xs, 10.0) lj_energy(xp, 10.0) tol=1e-12
x3 = [0.0 1.1 0.0; 0.0 0.0 1.1; 0.0 0.0 0.0]
v(r) = 4 * (r^-12 - r^-6) - ecut
@check_close lj_energy(x3, 10.0) 2v(1.1) + v(1.1 * sqrt(2)) tol=1e-12
@check_close lj_energy(x3, 10.0; rc=1.5) 2 * (4 * (1.1^-12 - 1.1^-6) - 4 * (1.5^-12 - 1.5^-6)) tol=1e-12
check_done()
```

**Line by line.** For each pair, each component of the displacement is mapped to its nearest periodic image with `d − L·round(d/L)`, which works for positions anywhere, including those shifted by whole box lengths (the fourth test). Comparing r² with rc² avoids a square root, and 1/r⁶ is computed once and squared for 1/r¹². Each pair inside the cutoff contributes V(r) − V(rc), so the energy is continuous as pairs cross the cutoff. The third particle in the last tests sits at distance 1.1√2 ≈ 1.556 from the second: inside the default cutoff but outside `rc = 1.5`, which the last test uses to check that `rc` changes both the cutoff and the shift. The starter ignores periodicity, the cutoff and the shift.
:::

:::exercise Pairs from a cell list
Write `cell_pairs(x, L, rc)` that returns the number of distinct pairs (i < j) with minimum-image distance below `rc`, using a cell list: build cells of side ≥ `rc` with `nc = floor(Int, L / rc)` cells per side (assume `nc ≥ 3`), then for each particle check only particles in its own and the 26 neighbouring cells (with periodic wrap-around of cell indices), counting each pair once. The tests compare with a brute-force count.

```julia starter
function cell_pairs(x, L, rc)
    N = size(x, 2)
    return count(1:N-1) do i
        d = x[:, i] - x[:, i+1]
        sqrt(sum(abs2, d)) < rc
    end
end
```

```julia solution
function cell_pairs(x, L, rc)
    N = size(x, 2)
    nc = floor(Int, L / rc)
    cellof(i) = ntuple(k -> mod(floor(Int, x[k, i] / L * nc), nc), 3)
    head = zeros(Int, nc, nc, nc); next = zeros(Int, N)
    for i in 1:N
        c = cellof(i)
        next[i] = head[c[1]+1, c[2]+1, c[3]+1]
        head[c[1]+1, c[2]+1, c[3]+1] = i
    end
    npairs = 0
    for i in 1:N
        cx, cy, cz = cellof(i)
        for ox in -1:1, oy in -1:1, oz in -1:1
            j = head[mod(cx + ox, nc) + 1, mod(cy + oy, nc) + 1, mod(cz + oz, nc) + 1]
            while j != 0
                if j > i                                  # count each pair once
                    r2 = 0.0
                    for k in 1:3
                        d = x[k, i] - x[k, j]; d -= L * round(d / L); r2 += d^2
                    end
                    r2 < rc^2 && (npairs += 1)
                end
                j = next[j]
            end
        end
    end
    return npairs
end
```

```julia tests
using Random
function brute_pairs(x, L, rc)
    N = size(x, 2); n = 0
    for i in 1:N-1, j in i+1:N
        r2 = sum(k -> (d = x[k, i] - x[k, j]; d -= L * round(d / L); d^2), 1:3)
        r2 < rc^2 && (n += 1)
    end
    return n
end
rng = Xoshiro(5)
x = 10.0 .* rand(rng, 3, 400)
@check cell_pairs(x, 10.0, 2.5) == brute_pairs(x, 10.0, 2.5)
@check cell_pairs(x, 10.0, 3.2) == brute_pairs(x, 10.0, 3.2)        # 3 cells per side
y = 12.0 .* rand(rng, 3, 300) .- 6.0                                 # coordinates outside [0, L)
@check cell_pairs(y, 12.0, 2.0) == brute_pairs(y, 12.0, 2.0)
@check cell_pairs([0.1 9.9; 5.0 5.0; 5.0 5.0], 10.0, 1.0) == 1       # a pair across the boundary
check_done()
```

**Line by line.** `cellof` computes the integer cell coordinates of a particle, with `mod` making it robust to unwrapped coordinates (the third test). The linked lists `head`/`next` are built in one pass. For each particle, the 27 cells around its own are visited, wrapping cell indices periodically; inside, only partners with `j > i` are counted, so each pair is counted exactly once, whichever cell it is found from. Because cells are at least `rc` wide and there are at least 3 per side, every pair within `rc` lies in neighbouring cells and no cell is visited twice for the same particle. With 4 cells per side each particle is compared with about 27/64 of the system; for larger boxes the saving grows. The starter only looks at consecutive particles and ignores periodicity.
:::

## Challenge questions

**1.** Your NVE simulation's energy drifts steadily upwards. List the likely causes, in the order you would check them.

:::answer Answer
(1) **Force–energy inconsistency**: a sign or factor error in the force, or an unshifted potential (energy jumps when pairs cross the cutoff); check the force against a numerical derivative of the energy. (2) **Time step too large**: the drift should fall rapidly (as Δt² for the fluctuation) when Δt is halved; LJ typically needs Δt ≈ 0.001–0.005. (3) **Minimum-image or cell-list bugs**: missing pairs near the boundary, or rc > L/2 so that a particle should interact with two images of the same partner. (4) A thermostat or velocity manipulation accidentally left on, or positions wrapped without updating the cell lists. (5) Floating-point accumulation is rarely the cause at these run lengths.
:::

**2.** Why does the simulation report a pressure that depends noticeably on r_c, even though the forces beyond r_c are tiny?

:::answer Answer
The attractive tail of the LJ potential decays as r⁻⁶, but the number of neighbours at distance r grows as r², so the neglected contribution to the energy and virial, ∫_{rc}^∞ r²·r⁻⁶ dr ∝ rc⁻³, is not negligible for rc = 2.5 (several percent of the pressure in the liquid). Standard practice adds analytic **tail corrections** assuming g(r) = 1 beyond rc: for the pressure ΔP = (16/3)πρ²[(2/3)rc⁻⁹ − rc⁻³], and for the energy per particle ΔU = (8/3)πρ[(1/3)rc⁻⁹ − rc⁻³]. Results should be reported with the cutoff and the corrections stated, since "LJ fluid with rc = 2.5, shifted" is a slightly different model from the full potential.
:::

**3.** How would you parallelise the cell-list force loop with threads without data races?

:::answer Answer
The race comes from Newton's third law: two threads may update the force on the same particle. Options: (1) skip the third-law trick and let each thread compute the full force on its own particles only (twice the pair work, but no shared writes, and it scales well); (2) give each task its own force array and add them at the end (memory per task, a reduction step); (3) colour the cells so that cells processed simultaneously are never neighbours; (4) atomics on the force array (usually slow). Option (1) or (2), with chunks of cells per task as in Module 18, is the common choice on CPUs; GPU codes typically use (1).
:::

## Module project: a 3D Lennard-Jones liquid

**Goal.** Put everything together into a working MD code and use it.

1. Start 256 particles on an fcc lattice (4×4×4 unit cells) at density ρ = 0.8, with velocities for T = 1.0.
2. Compute forces with a cell list and Newton's third law, integrate with velocity Verlet at Δt = 0.004.
3. Equilibrate for 1000 steps with velocity rescaling every 10 steps, then run 4000 NVE production steps.
4. Measure the temperature, potential energy per particle and pressure (with tail corrections), with error bars from binning; the drift of the total energy; g(r) (print its first peak and minimum); the MSD and the diffusion coefficient D.
5. Check the cell-list forces against the naive O(N²) loop and compare their speed for N = 256 and N = 2048.

:::answer Full solution with line-by-line explanation
```julia heavy
using Random, Statistics, LinearAlgebra

const RC = 2.5
const ECUT = 4 * (RC^-12 - RC^-6)
fix(v, d) = round(v; digits=d)

# ---- setup ----
function fcc(ncell, ρ)
    a = (4 / ρ)^(1/3); L = ncell * a
    basis = ((0.25, 0.25, 0.25), (0.75, 0.75, 0.25), (0.75, 0.25, 0.75), (0.25, 0.75, 0.75))
    x = zeros(3, 4ncell^3); k = 0
    for i in 0:ncell-1, j in 0:ncell-1, l in 0:ncell-1, b in basis
        k += 1
        x[:, k] .= a .* (i + b[1], j + b[2], l + b[3])
    end
    return x, L
end
temperature(v) = sum(abs2, v) / (3 * size(v, 2) - 3)

# ---- forces ----
mutable struct CellList
    nc::Int
    head::Array{Int,3}
    next::Vector{Int}
end
CellList(L, N) = (nc = max(3, floor(Int, L / RC)); CellList(nc, zeros(Int, nc, nc, nc), zeros(Int, N)))
cellidx(xk, L, nc) = mod(floor(Int, xk / L * nc), nc) + 1

function forces_cells!(f, x, L, cl::CellList)
    nc, head, next = cl.nc, cl.head, cl.next
    fill!(head, 0)
    @inbounds for i in axes(x, 2)
        c1, c2, c3 = cellidx(x[1, i], L, nc), cellidx(x[2, i], L, nc), cellidx(x[3, i], L, nc)
        next[i] = head[c1, c2, c3]; head[c1, c2, c3] = i
    end
    fill!(f, 0.0)
    epot = 0.0; vir = 0.0
    @inbounds for i in axes(x, 2)
        xi, yi, zi = x[1, i], x[2, i], x[3, i]
        ci = (cellidx(xi, L, nc), cellidx(yi, L, nc), cellidx(zi, L, nc))
        for ox in -1:1, oy in -1:1, oz in -1:1
            j = head[mod1(ci[1] + ox, nc), mod1(ci[2] + oy, nc), mod1(ci[3] + oz, nc)]
            while j != 0
                if j > i
                    dx = xi - x[1, j]; dx -= L * round(dx / L)
                    dy = yi - x[2, j]; dy -= L * round(dy / L)
                    dz = zi - x[3, j]; dz -= L * round(dz / L)
                    r2 = dx^2 + dy^2 + dz^2
                    if r2 < RC^2
                        ir2 = 1 / r2; ir6 = ir2^3
                        fr = 24 * ir6 * (2ir6 - 1) * ir2
                        f[1, i] += fr * dx; f[2, i] += fr * dy; f[3, i] += fr * dz
                        f[1, j] -= fr * dx; f[2, j] -= fr * dy; f[3, j] -= fr * dz
                        epot += 4 * ir6 * (ir6 - 1) - ECUT
                        vir += fr * r2
                    end
                end
                j = next[j]
            end
        end
    end
    return epot, vir
end

function forces_naive!(f, x, L)
    fill!(f, 0.0); epot = 0.0; vir = 0.0
    @inbounds for i in 1:size(x, 2)-1, j in i+1:size(x, 2)
        dx = x[1, i] - x[1, j]; dx -= L * round(dx / L)
        dy = x[2, i] - x[2, j]; dy -= L * round(dy / L)
        dz = x[3, i] - x[3, j]; dz -= L * round(dz / L)
        r2 = dx^2 + dy^2 + dz^2
        r2 >= RC^2 && continue
        ir2 = 1 / r2; ir6 = ir2^3; fr = 24 * ir6 * (2ir6 - 1) * ir2
        f[1, i] += fr * dx; f[2, i] += fr * dy; f[3, i] += fr * dz
        f[1, j] -= fr * dx; f[2, j] -= fr * dy; f[3, j] -= fr * dz
        epot += 4 * ir6 * (ir6 - 1) - ECUT; vir += fr * r2
    end
    return epot, vir
end

# ---- the simulation ----
function run_md(; ncell=4, ρ=0.8, T0=1.0, dt=0.004, nequil=1000, nprod=4000, rng=Xoshiro(42))
    x, L = fcc(ncell, ρ); N = size(x, 2); V = L^3
    v = randn(rng, 3, N); v .-= sum(v; dims=2) ./ N; v .*= sqrt(T0 / temperature(v))
    f = similar(x); cl = CellList(L, N)
    epot, vir = forces_cells!(f, x, L, cl)
    xu0 = copy(x)                                   # positions are never wrapped: they are already "unwrapped"
    E = Float64[]; Tm = Float64[]; U = Float64[]; P = Float64[]; msd = Float64[]
    nbins = 100; rmax = L / 2; hist = zeros(Int, nbins); nsamples = 0
    for step in 1:nequil+nprod
        @. v += 0.5dt * f
        @. x += dt * v
        epot, vir = forces_cells!(f, x, L, cl)
        @. v += 0.5dt * f
        if step <= nequil
            step % 10 == 0 && (v .*= sqrt(T0 / temperature(v)))        # velocity rescaling
            step == nequil && (xu0 .= x)                                 # MSD reference at the start of production
            continue
        end
        T = temperature(v); ekin = 0.5 * sum(abs2, v)
        push!(E, (ekin + epot) / N); push!(Tm, T); push!(U, epot / N); push!(P, ρ * T + vir / (3V))
        push!(msd, sum(abs2, x .- xu0) / N)
        if step % 20 == 0                                                 # g(r) every 20 steps
            nsamples += 1
            @inbounds for i in 1:N-1, j in i+1:N
                r2 = 0.0
                for k in 1:3
                    d = x[k, i] - x[k, j]; d -= L * round(d / L); r2 += d^2
                end
                r = sqrt(r2)
                r < rmax && (hist[1 + floor(Int, r / rmax * nbins)] += 2)
            end
        end
    end
    dr = rmax / nbins
    rs = [(k - 0.5) * dr for k in 1:nbins]
    g = [hist[k] / (nsamples * N * ρ * 4π / 3 * (k^3 - (k - 1)^3) * dr^3) for k in 1:nbins]
    return (; L, N, ρ, E, Tm, U, P, msd, rs, g, dt)
end

function binning_error(x)
    y = collect(x); best = std(y) / sqrt(length(y))
    while length(y) >= 64
        y = [(y[2i-1] + y[2i]) / 2 for i in 1:length(y)÷2]
        best = max(best, std(y) / sqrt(length(y)))
    end
    return best
end

res = run_md()
ρ = res.ρ
tailU = 8π / 3 * ρ * (RC^-9 / 3 - RC^-3)
tailP = 16π / 3 * ρ^2 * (2RC^-9 / 3 - RC^-3)
println("N = ", res.N, ", ρ = ", ρ, ", L = ", fix(res.L, 3), ", production ", length(res.E), " steps")
println("T     = ", fix(mean(res.Tm), 4), " ± ", fix(binning_error(res.Tm), 4))
println("U/N   = ", fix(mean(res.U), 4), " ± ", fix(binning_error(res.U), 4), "   (with tail correction: ", fix(mean(res.U) + tailU, 4), ")")
println("P     = ", fix(mean(res.P), 4), " ± ", fix(binning_error(res.P), 4), "   (with tail correction: ", fix(mean(res.P) + tailP, 4), ")")
drift = (mean(res.E[end-199:end]) - mean(res.E[1:200]))
println("E/N   = ", fix(mean(res.E), 5), ";  drift over the run ", round(drift; sigdigits=2), ",  fluctuation (std) ", round(std(res.E); sigdigits=2))

kpk = argmax(res.g)
kmin = kpk + argmin(res.g[kpk:kpk+30]) - 1
println("g(r): first peak ", fix(res.g[kpk], 2), " at r = ", fix(res.rs[kpk], 3), ", first minimum ", fix(res.g[kmin], 2),
        " at r = ", fix(res.rs[kmin], 3), ", g → ", fix(mean(res.g[end-10:end]), 3), " at large r")
for k in 5:5:60
    println("  r = ", rpad(fix(res.rs[k], 2), 5), " ", "#"^round(Int, 15 * res.g[k]))
end

t = res.dt .* (1:length(res.msd))
late = length(t)÷2:length(t)                           # fit the linear (diffusive) part
D = (sum((t[late] .- mean(t[late])) .* (res.msd[late] .- mean(res.msd[late]))) / sum(abs2, t[late] .- mean(t[late]))) / 6
println("MSD(t = ", fix(t[end], 1), ") = ", fix(res.msd[end], 3), ";  diffusion coefficient D = ", fix(D, 4))

# ---- check and time the two force routines ----
for ncell in (4, 8)
    x, L = fcc(ncell, 0.8); x .+= 0.05 .* randn(Xoshiro(3), size(x)); N = size(x, 2)
    f1 = similar(x); f2 = similar(x); cl = CellList(L, N)
    e1, w1 = forces_naive!(f1, x, L); e2, w2 = forces_cells!(f2, x, L, cl)
    t1 = @elapsed forces_naive!(f1, x, L)
    t2 = @elapsed forces_cells!(f2, x, L, cl)
    println("N = ", lpad(N, 4), ": forces agree ", f1 ≈ f2 && e1 ≈ e2 && w1 ≈ w2, ";  naive ", fix(t1 * 1e3, 2),
            " ms, cell list ", fix(t2 * 1e3, 2), " ms")
end
```

**Results.** The fcc crystal melts during equilibration, while the thermostat holds T near 1.0. In production the temperature is free to fluctuate and averages 1.03 ± 0.002, with U/N = −4.66 (−5.09 with the tail correction) and a pressure of 1.84 (1.16 with the tail correction, which lowers it by about 0.7). These numbers belong to this particular model (cut and shifted at 2.5); compare with the Lennard-Jones equation-of-state literature only after accounting for the cutoff. The total energy per particle fluctuates by about 10⁻⁴ and drifts by less than that over 4000 steps: velocity Verlet with a shifted potential conserves energy well. g(r) has its first peak of about 2.6 near r ≈ 1.08 (the nearest-neighbour shell), a minimum of about 0.66 near r ≈ 1.56, a weaker second peak around r ≈ 2.1, and tends to 1 at large r: the signature of a liquid. The MSD grows linearly at late times with D ≈ 0.05 in reduced units. Both force routines agree to rounding error. For N = 256 the naive loop is actually faster: the box has only 3 cells per side, so each particle still examines every cell, and the list bookkeeping is pure overhead. For N = 2048 (5 cells per side) the cell list wins, and its advantage grows in proportion to N: ten times more particles means 100 times more work for the naive loop but only 10 times more for the cell list. Visiting only half of the neighbour cells (a "half shell") instead of filtering with `j > i` would roughly double the cell-list speed.

**Line by line.**

- `fcc` places 4 atoms per cubic unit cell with lattice constant a = (4/ρ)^(1/3), the densest packing; starting from a lattice avoids the huge forces of randomly overlapping particles.
- `CellList` is a `mutable struct` holding preallocated arrays, created once and reused every step, so the force routine allocates nothing (Module 16). With L ≈ 6.8 there are only 3 cells per side, the minimum for the 27-cell scheme to visit each neighbour cell once.
- `forces_cells!` rebuilds the cell lists every step (cheap, O(N)), then for each particle walks its 27 cells and handles each pair once (`j > i`), applying Newton's third law. Positions are never wrapped into the box: `cellidx` uses `mod`, and the minimum image uses `round`, so unwrapped coordinates work everywhere, and they are exactly what the MSD needs.
- In `run_md`, the four broadcast lines are velocity Verlet. During equilibration, velocities are rescaled every 10 steps; at the last equilibration step the MSD reference is set. Production records the energy, temperature, potential energy and virial pressure each step, the MSD each step, and the g(r) histogram every 20 steps (it is O(N²), so not every step). Each pair adds 2 to the histogram, once for each particle's point of view.
- g(r) divides the counts by the number of samples, particles and the ideal-gas number of particles in each shell, ρ·(4π/3)(r_out³ − r_in³).
- The tail corrections assume g(r) = 1 beyond the cutoff; they are added to compare with the full LJ potential.
- `binning_error` is the exercise from Module 22: MD samples are strongly correlated from step to step.
- D comes from a least-squares slope of the second half of the MSD curve, where motion is diffusive, divided by 6 (three dimensions).
- The final loop checks that the two force routines give identical forces, energies and virials on a perturbed lattice, then times one evaluation each (after a first, compiling call).
:::
