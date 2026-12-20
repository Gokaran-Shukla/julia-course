---
title: "Capstone: Quantum Lattice Models"
part: Part VI · Capstones and Practice
focus: ★★★ Essential
time: 14 h
summary: A second capstone, from condensed-matter physics — tight-binding models (the 1D chain, Bloch's theorem, band structures and densities of states, graphene and its Dirac points) and the exact diagonalization of the Hubbard model (many-fermion states as bit strings, the Jordan–Wigner sign, conserved quantum numbers and basis indexing, building the sparse Hamiltonian, Lanczos for the ground state, correlation functions). Validation against exact limits throughout. Project: the half-filled Hubbard ring — ground-state energy from weak to strong coupling, the free-fermion and Heisenberg limits, double occupancy, antiferromagnetic spin correlations, and the opening of the Mott charge gap.
---

This capstone builds the two workhorse computations of quantum condensed-matter theory: **tight-binding band structures**, which describe non-interacting electrons in a crystal, and **exact diagonalization** (ED) of an interacting model, the Hubbard model, which captures magnetism and the Mott insulator. Both are short programs once you know the representation tricks, and both reward the habits of this course: generic code, sparse matrices and Krylov methods (Module 24), bit manipulation (Module 2), and validation against limits you can solve by hand.

## 28.1 Tight binding and Bloch's theorem

In a tight-binding model, electrons hop between orbitals on lattice sites with amplitude −t: H = −t Σ_⟨ij⟩ (c†_i c_j + h.c.). For a ring of N sites the Hamiltonian is an N×N matrix with −t on the off-diagonals and in the corners (periodic boundary). Translation symmetry means the eigenstates are plane waves (**Bloch's theorem**), with energies ε(k) = −2t·cos k for k = 2πm/N: the band structure.

```julia
using LinearAlgebra
function ring(N; t=1.0)
    H = zeros(N, N)
    for i in 1:N
        j = mod1(i + 1, N)
        H[i, j] = H[j, i] = -t
    end
    return H
end
N = 12
E = eigvals(Symmetric(ring(N)))
ks = [2π * m / N for m in 0:N-1]
Ebloch = sort(-2cos.(ks))
println("numerical: ", round.(E; digits=4))
println("Bloch:     ", round.(Ebloch; digits=4))
println("match: ", E ≈ Ebloch, "   bandwidth 4t = ", round(E[end] - E[1]; digits=4))
```

For a lattice with several sites per unit cell, Bloch's theorem reduces the infinite problem to a small matrix H(k) per wave vector k, of size equal to the number of orbitals per cell. Diagonalising H(k) along a path through the Brillouin zone gives the **band structure**; summing over a fine k-grid gives the **density of states** (DOS).

## 28.2 Graphene: two sites per cell and Dirac cones

Graphene's honeycomb lattice has two carbon atoms (A and B) per unit cell, and each A atom hops to three B neighbours. With lattice vectors a₁ = (1, 0)·a and a₂ = (1/2, √3/2)·a, the Bloch Hamiltonian is

H(k) = [0 −t·f(k); −t·f(k)* 0], with f(k) = 1 + e^(−ik·a₁) + e^(−ik·a₂),

so ε±(k) = ±t|f(k)|. The two bands touch at the corners **K** of the Brillouin zone, where f(K) = 0, in cones with linear dispersion: electrons there behave as massless Dirac fermions.

```julia
using LinearAlgebra
const a1 = [1.0, 0.0]; const a2 = [0.5, sqrt(3) / 2]
fk(k) = 1 + cis(-dot(k, a1)) + cis(-dot(k, a2))           # cis(θ) = exp(iθ)
Hk(k; t=1.0) = [0 -t * fk(k); -t * conj(fk(k)) 0]
# reciprocal lattice vectors: bᵢ · aⱼ = 2π δᵢⱼ
B = 2π * inv([a1 a2])'                                     # columns b₁, b₂
b1, b2 = B[:, 1], B[:, 2]
Γ = [0.0, 0.0]; K = (2b1 + b2) / 3; M = b1 / 2
println("check bᵢ·aⱼ: ", round.([dot(b1, a1) dot(b1, a2); dot(b2, a1) dot(b2, a2)] ./ 2π; digits=12))
for (name, k) in (("Γ", Γ), ("M", M), ("K", K))
    println(rpad(name, 2), " energies: ", round.(eigvals(Hermitian(Hk(k))); digits=6))
end
# band structure along Γ → M → K → Γ, printed coarsely
path = vcat([Γ + s * (M - Γ) for s in range(0, 1; length=6)], [M + s * (K - M) for s in range(0, 1; length=6)][2:end],
            [K + s * (Γ - K) for s in range(0, 1; length=6)][2:end])
println("upper band along Γ-M-K-Γ: ", round.([abs(fk(k)) for k in path]; digits=3))
# Dirac cone: near K the gap closes linearly, slope (3/2) t a
for q in (0.1, 0.01, 0.001)
    println("|k - K| = ", q, ":  ε₊ = ", round(abs(fk(K + [q, 0.0])); sigdigits=5), "   (3/2)q = ", 1.5q)
end
```

The bands span −3t to 3t (at Γ, f = 3), and at K the energy vanishes, rising linearly with slope v = (3/2)ta (in units ħ = 1): the Dirac cone that gives graphene its remarkable electronic properties.

The **density of states** follows by histogramming ε(k) over a uniform k-grid in the Brillouin zone (k = (i/n)b₁ + (j/n)b₂):

```julia
using LinearAlgebra
const a1 = [1.0, 0.0]; const a2 = [0.5, sqrt(3) / 2]
B = 2π * inv([a1 a2])'; b1, b2 = B[:, 1], B[:, 2]
absf(k) = abs(1 + cis(-dot(k, a1)) + cis(-dot(k, a2)))
n = 600
energies = Float64[]
for i in 0:n-1, j in 0:n-1
    e = absf((i / n) * b1 + (j / n) * b2)
    push!(energies, e, -e)
end
edges = range(-3, 3; length=31)
counts = [count(e -> edges[m] <= e < edges[m+1], energies) for m in 1:30]
dos = counts ./ (length(energies) * step(edges))           # normalised: ∫ DOS dE = 1
for m in 1:2:30
    println(lpad(round((edges[m] + edges[m+1]) / 2; digits=1), 5), " ", "#"^round(Int, 120 * dos[m]))
end
```

The DOS vanishes linearly at E = 0 (the Dirac point: few states near the cones) and has logarithmic **van Hove singularities** at E = ±t, from the saddle points at M. The same code, with a different H(k), gives the bands of any crystal in a tight-binding description, including Wannier Hamiltonians from DFT.

:::quiz single
Why does a tight-binding model with 2 orbitals per unit cell give 2 bands, however large the crystal?
- [ ] because the Hamiltonian is always a 2×2 matrix for a crystal of any size
- [x] because Bloch's theorem block-diagonalises H into a 2×2 matrix H(k) for each of the N allowed wave vectors, giving 2 eigenvalues per k
- [ ] because only 2 electrons can occupy each band
- [ ] because the two orbitals are always degenerate
> The full Hamiltonian is 2N×2N for N unit cells, but translation symmetry makes it block-diagonal in the plane-wave basis, with one 2×2 block per wave vector. As N grows, the k values fill the Brillouin zone densely and the 2N eigenvalues form two continuous bands.
:::

## 28.3 Many electrons: the Hubbard model

Electrons also repel each other. The **Hubbard model** keeps only the strongest part, an energy U when two electrons (necessarily of opposite spin) occupy the same site:

H = −t Σ_⟨ij⟩,σ (c†_iσ c_jσ + h.c.) + U Σ_i n_i↑ n_i↓.

With U = 0 it is the tight-binding model; with t = 0 every site is either empty, singly occupied or doubly occupied. In between lies rich physics: at half filling (one electron per site) and large U, charge motion freezes into a **Mott insulator**, while the spins order antiferromagnetically, coupled by an effective exchange J = 4t²/U.

No longer can we diagonalise a single-particle matrix: the Hilbert space is the space of all many-electron configurations, of dimension 4^L for L sites. **Exact diagonalization** builds the Hamiltonian in that space and finds its lowest eigenstates with Lanczos. The key tools:

1. **Bit strings.** A configuration of one spin species on L sites is an integer whose bit i is the occupation of site i. Hopping from site j to site i clears bit j and sets bit i.
2. **Fermion signs.** Fermion operators anticommute, so with a fixed ordering of orbitals, c†_i c_j picks up a sign (−1) raised to the number of occupied orbitals strictly between i and j: the **Jordan–Wigner string**. Getting this sign right is the classic ED bug.
3. **Conservation laws.** H conserves N↑ and N↓ separately, so it is block-diagonal: build only the block (sector) you need. For L = 8 at half filling, the (N↑, N↓) = (4, 4) sector has 70² = 4900 states instead of 4⁸ = 65 536.
4. **Indexing.** A state in a sector is a pair (up configuration, down configuration); a lookup table maps each configuration of one species to its position in that species' list, so that the matrix index is computed in O(1).

```julia
L = 6
config = Int(0b010110)          # sites 1, 2, 4 occupied (bit 0 = site 0 … bit 5 = site 5); 0b literals are unsigned, so convert
println("occupied sites: ", [i for i in 0:L-1 if (config >> i) & 1 == 1], "   count_ones = ", count_ones(config))
"Apply c†_i c_j to configuration s; return (new configuration, sign) or nothing."
function hop(s::Int, i::Int, j::Int)
    (s >> j) & 1 == 1 || return nothing                     # site j must be occupied
    i != j && (s >> i) & 1 == 1 && return nothing           # site i must be empty (unless i == j)
    lo, hi = minmax(i, j)
    between = s & (((1 << hi) - 1) ⊻ ((1 << (lo + 1)) - 1)) # bits strictly between lo and hi
    sign = iseven(count_ones(between)) ? 1 : -1
    return (s ⊻ (1 << j)) | (1 << i), sign
end
println(hop(config, 0, 1))      # neighbours: no sign
println(hop(config, 5, 1))      # passes the electrons on sites 2 and 4: sign +1
println(hop(config, 3, 1))      # passes one electron (site 2): sign -1
println(hop(config, 2, 1))      # site 2 is occupied: no result
basis(L, n) = [s for s in 0:(1 << L)-1 if count_ones(s) == n]
println("half-filled sector of one spin on 8 sites: ", length(basis(8, 4)), " states; both spins: ", length(basis(8, 4))^2)
```

The sign logic is the part to test most carefully. A good check is a quantity known exactly, which is how the project validates the whole Hamiltonian: at U = 0 the many-body ground-state energy must equal the sum of the lowest single-particle energies of the ring, filled with N↑ and N↓ electrons.

:::quiz multi
Which statements about exact diagonalization of the Hubbard model are true? (Select all that apply.)
- [x] the Hilbert space grows as 4^L, so ED is limited to roughly 20 sites even with symmetries
- [x] restricting to fixed N↑ and N↓ reduces the matrix size because H conserves both
- [ ] fermion signs can be ignored for hopping between nearest neighbours on a ring
- [x] Lanczos needs only matrix–vector products, so the Hamiltonian can be stored sparsely or applied on the fly
- [ ] at half filling and large U, the ground-state energy approaches zero because hopping is suppressed
> The full space is 4^L; conservation laws split it into blocks, and translations and spin symmetry reduce it further, but growth stays exponential. On a ring, the hop across the boundary (site L−1 to site 0) passes all the other electrons of that spin and can carry a sign. At large U the energy approaches −(4t²/U)·(…) from virtual hopping, the Heisenberg superexchange: small, but negative and nonzero.
:::

## Exercises

:::exercise Graphene band energies
Write `graphene_bands(k; t=1.0)` returning the tuple `(ε₋, ε₊)` of the two band energies at the 2D wave vector `k` (a 2-element vector), using the lattice vectors a₁ = (1, 0) and a₂ = (1/2, √3/2) and f(k) = 1 + e^(−ik·a₁) + e^(−ik·a₂). Also write `bandwidth_and_gap(n; t=1.0)` that samples a uniform n×n grid in the Brillouin zone (k = (i/n)·b₁ + (j/n)·b₂ for i, j in 0:n−1, with reciprocal vectors bᵢ·aⱼ = 2πδᵢⱼ) and returns `(maximum ε₊ − minimum ε₋, minimum over the grid of ε₊ − ε₋)`.

```julia starter
using LinearAlgebra
graphene_bands(k; t=1.0) = (-t, t)
bandwidth_and_gap(n; t=1.0) = (2t, 2t)
```

```julia solution
using LinearAlgebra
const A1 = [1.0, 0.0]
const A2 = [0.5, sqrt(3) / 2]
function graphene_bands(k; t=1.0)
    f = 1 + cis(-dot(k, A1)) + cis(-dot(k, A2))
    e = abs(t) * abs(f)
    return (-e, e)
end
function bandwidth_and_gap(n; t=1.0)
    B = 2π * inv([A1 A2])'                     # columns are b₁ and b₂
    b1, b2 = B[:, 1], B[:, 2]
    emax, emin, gap = -Inf, Inf, Inf
    for i in 0:n-1, j in 0:n-1
        lo, hi = graphene_bands((i / n) * b1 + (j / n) * b2; t)
        emax = max(emax, hi); emin = min(emin, lo); gap = min(gap, hi - lo)
    end
    return emax - emin, gap
end
```

```julia tests
using LinearAlgebra
@check all(isapprox.(graphene_bands([0.0, 0.0]), (-3.0, 3.0)))
B = 2π * inv([[1.0, 0.0] [0.5, sqrt(3) / 2]])'
K = (2B[:, 1] + B[:, 2]) / 3
@check abs(graphene_bands(K)[2]) < 1e-12
@check all(isapprox.(graphene_bands(B[:, 1] / 2), (-1.0, 1.0)))
@check all(isapprox.(graphene_bands([0.3, -0.2]; t=2.5), 2.5 .* graphene_bands([0.3, -0.2])))
w, g = bandwidth_and_gap(30)
@check_close w 6.0 tol=1e-9
@check g < 1e-9                                  # n divisible by 3: the K point lies on the grid
w2, g2 = bandwidth_and_gap(31)
@check 0 < g2 < 0.5                              # K is missed, so a small fake gap appears
check_done()
```

**Line by line.** `cis(θ)` computes e^(iθ) more cheaply than `exp(im*θ)`. The bands are ±t|f(k)|, symmetric because the honeycomb lattice is bipartite. The reciprocal vectors are the columns of 2π(Aᵀ)⁻¹ where A has a₁ and a₂ as columns, which guarantees bᵢ·aⱼ = 2πδᵢⱼ. In grid coordinates the K point sits at (2/3, 1/3), so it lies on the grid only when n is divisible by 3; otherwise the minimum gap found on the grid is small but positive. That last test is the point of the exercise: **a gap seen on a finite k-grid isn't necessarily a real gap**, a classic pitfall in band-structure work. The starter returns flat bands.
:::

:::exercise Fermion hopping with the Jordan–Wigner sign
Write `apply_hop(s, i, j)` that applies c†_i c_j (sites numbered from 0, bit k of `s` = occupation of site k) to the configuration `s`. Return `nothing` if the result is zero; otherwise return `(s′, sign)`, with sign = (−1)^(number of occupied sites strictly between i and j). For `i == j` the operator is the number operator nⱼ: return `(s, 1)` if site j is occupied. Then write `hopping_matrix(L, n)` returning the dense matrix of H = −Σ_{k=0}^{L−1} (c†_{k+1} c_k + c†_k c_{k+1}) on a ring (site L ≡ 0) in the basis of all L-bit configurations with `n` particles, in increasing numerical order.

```julia starter
apply_hop(s, i, j) = ((s >> j) & 1 == 1 ? ((s ⊻ (1 << j)) | (1 << i), 1) : nothing)
function hopping_matrix(L, n)
    states = [s for s in 0:(1 << L)-1 if count_ones(s) == n]
    return zeros(length(states), length(states))
end
```

```julia solution
function apply_hop(s::Integer, i::Integer, j::Integer)
    (s >> j) & 1 == 1 || return nothing
    i == j && return (s, 1)
    (s >> i) & 1 == 1 && return nothing
    lo, hi = minmax(i, j)
    mask = ((1 << hi) - 1) ⊻ ((1 << (lo + 1)) - 1)        # bits lo+1 … hi-1
    sign = iseven(count_ones(s & mask)) ? 1 : -1
    return ((s ⊻ (1 << j)) | (1 << i), sign)
end
function hopping_matrix(L, n)
    states = [s for s in 0:(1 << L)-1 if count_ones(s) == n]
    index = Dict(s => k for (k, s) in enumerate(states))
    H = zeros(length(states), length(states))
    for (col, s) in enumerate(states), k in 0:L-1
        k1 = mod(k + 1, L)
        for (i, j) in ((k1, k), (k, k1))
            r = apply_hop(s, i, j)
            r === nothing && continue
            H[index[r[1]], col] -= r[2]
        end
    end
    return H
end
```

```julia tests
using LinearAlgebra
@check apply_hop(0b0110, 0, 1) == (0b0101, 1)
@check apply_hop(0b10110, 0, 4) == (0b00111, 1)            # passes two electrons
@check apply_hop(0b01110, 0, 3) == (0b00111, 1)            # passes two electrons (sites 1, 2)
@check apply_hop(0b0101, 3, 0) == (0b1100, -1)             # passes one electron (site 2)
@check apply_hop(0b0110, 1, 2) === nothing
@check apply_hop(0b0100, 2, 2) == (0b0100, 1)
H = hopping_matrix(6, 3)
@check size(H) == (20, 20) && H == H'
ε = sort(-2cos.(2π .* (0:5) ./ 6))                          # single-particle levels of the ring
@check_close eigvals(Symmetric(H))[1] sum(ε[1:3]) tol=1e-10  # odd n on a ring: periodic boundary works directly
H4 = hopping_matrix(4, 2)                                   # even n: here the boundary hop carries a sign
ε4 = sort(-2cos.(2π .* (0:3) ./ 4))
@check_close eigvals(Symmetric(H4))[1] sum(ε4[1:2]) tol=1e-10
check_done()
```

**Line by line.** The mask has ones exactly on the bits strictly between `lo` and `hi`: `(1 << hi) − 1` sets bits 0…hi−1, and XOR with `(1 << (lo+1)) − 1` clears bits 0…lo. The parity of the occupied bits in that window gives the sign. `hopping_matrix` lists the configurations in numerical order, indexes them with a `Dict`, and for each state and each bond applies both hopping directions. The tests check the Jordan–Wigner sign directly and then physically: the many-fermion ground-state energy must equal the sum of the lowest single-particle energies of the periodic ring, k = 2πm/L. For an odd number of fermions the boundary hop passes an even number of others and no sign appears, so even a code that forgets the sign passes that test. For an even number of fermions the boundary hop passes an odd number of others and carries a minus sign; without it, the bit-string matrix describes hard-core bosons, whose energy here equals that of fermions with **antiperiodic** boundary conditions, and the second test fails. A bug that shows up only in some particle-number sectors is exactly why such tests matter. The starter never produces signs and returns an empty matrix.
:::

## Challenge questions

**1.** In exact diagonalization, how does translation symmetry reduce the work further, and what complication arises for fermions?

:::answer Answer
Momentum k is conserved on a ring, so the Hamiltonian is also block-diagonal in momentum sectors, each about L times smaller. One uses "representative" states, one per orbit of configurations under translations, and Bloch combinations of their translates. For fermions, translating a configuration reorders the creation operators, which introduces a sign (−1)^(number of transpositions) that must be included in the Bloch phases; translating an electron across the boundary passes the others, as in the exercise. Combining momentum with spin inversion, reflection and SU(2) reduces dimensions further, but each symmetry adds bookkeeping that must be validated against the unreduced code on small systems.
:::

**2.** At U = 0, the half-filled ring with L = 8 and N↑ = N↓ = 4 has a degenerate ground state. Why, and what do ED studies do about it?

:::answer Answer
With periodic boundary conditions the single-particle levels are −2cos(2πm/8): −2, then −√2 twice, then 0 twice (m = ±2), and so on. Four electrons of one spin fill −2 and the two −√2 levels, and the fourth must go into one of the two degenerate levels at 0: an **open shell**, so the many-body ground state is degenerate, and small perturbations decide which combination Lanczos returns. Threading a flux π through the ring, which is equivalent to **antiperiodic** boundary conditions (a factor −1 on the boundary hop), shifts the momenta to 2π(m + ½)/8, giving a non-degenerate **closed shell**. Choosing periodic or antiperiodic boundaries according to N_σ so as to get a closed shell is standard practice; finite-size results then converge more smoothly with L.
:::

**3.** The Lanczos ground-state energy is correct to 12 digits after 60 iterations, but a correlation function computed from the Lanczos vector is correct only to 6 digits. Why, and how do you improve it?

:::answer Answer
Eigenvalue errors are quadratic in the eigenvector error (the Rayleigh quotient is stationary at an eigenvector), so the energy converges to 10⁻¹² when the vector is only accurate to about 10⁻⁶, and observables linear in the vector's error inherit that 10⁻⁶. Run more Lanczos iterations (monitor the residual ‖Hψ − Eψ‖ rather than the energy), or refine with a few steps of inverse iteration or a second Lanczos pass started from the approximate ground state. Make sure the reconstructed eigenvector uses consistent Lanczos vectors (with reorthogonalisation, or by recomputing them in a second pass from the same start vector).
:::

## Module project: the half-filled Hubbard ring

**Goal.** Exact diagonalization of the one-dimensional Hubbard model on a ring of L = 8 sites at half filling (N↑ = N↓ = 4), with t = 1.

1. Build the (N↑, N↓) sector basis from bit strings and a lookup table, and the sparse Hamiltonian including the Jordan–Wigner signs.
2. Find the ground state with Lanczos (your own, with reorthogonalisation) and validate: at U = 0 against the free-fermion energy (with the boundary conditions discussed in challenge question 2), and at large U against the Heisenberg limit E ≈ J·(E_Heis − L/4) with J = 4t²/U, computing the Heisenberg ring energy by ED too.
3. Compute the ground-state energy per site and the double occupancy ⟨n↑n↓⟩ = (1/L) ∂E/∂U for U from 0 to 16.
4. Compute the spin correlation ⟨S^z_0 S^z_r⟩ at U = 8 and show the antiferromagnetic pattern.
5. Compute the charge gap Δ_c = E(N+1) + E(N−1) − 2E(N) and show that it opens with U (the Mott insulator).

:::answer Full solution with line-by-line explanation
```julia heavy
using LinearAlgebra, SparseArrays, Random

fix(v, d) = round(v; digits=d)

function hop(s::Int, i::Int, j::Int)
    (s >> j) & 1 == 1 || return 0, 0
    (s >> i) & 1 == 1 && return 0, 0
    lo, hi = minmax(i, j)
    mask = ((1 << hi) - 1) ⊻ ((1 << (lo + 1)) - 1)
    return (s ⊻ (1 << j)) | (1 << i), (iseven(count_ones(s & mask)) ? 1 : -1)
end
configs(L, n) = [s for s in 0:(1 << L)-1 if count_ones(s) == n]

"Sparse Hubbard Hamiltonian on an L-site ring in the sector (nup, ndn); bc = -1 gives antiperiodic boundaries."
function hubbard(L, nup, ndn, U; t=1.0, bc=-1)
    ups, dns = configs(L, nup), configs(L, ndn)
    iup = Dict(s => k for (k, s) in enumerate(ups)); idn = Dict(s => k for (k, s) in enumerate(dns))
    D = length(ups) * length(dns)
    index(a, b) = (iup[a] - 1) * length(dns) + idn[b]        # up-major ordering
    I = Int[]; J = Int[]; V = Float64[]
    for a in ups, b in dns
        col = index(a, b)
        push!(I, col); push!(J, col); push!(V, U * count_ones(a & b))    # doubly occupied sites
        for k in 0:L-1, (i, j) in ((mod(k + 1, L), k), (k, mod(k + 1, L)))
            tb = k == L - 1 ? t * bc : t                                   # the bond across the boundary
            a2, sg = hop(a, i, j)                                          # hop an up electron
            sg != 0 && (push!(I, index(a2, b)); push!(J, col); push!(V, -tb * sg))
            b2, sg = hop(b, i, j)                                          # hop a down electron
            sg != 0 && (push!(I, index(a, b2)); push!(J, col); push!(V, -tb * sg))
        end
    end
    return sparse(I, J, V, D, D), ups, dns
end

"Lowest eigenvalue and eigenvector by Lanczos with full reorthogonalisation."
function lanczos_ground(H; k=80, rng=Xoshiro(1))
    n = size(H, 1); k = min(k, n)
    V = zeros(n, k); α = zeros(k); β = zeros(k)
    v = randn(rng, n); V[:, 1] = v / norm(v); w = similar(v)
    m = k
    for j in 1:k
        mul!(w, H, view(V, :, j))
        α[j] = dot(view(V, :, j), w)
        w .-= α[j] .* view(V, :, j)
        j > 1 && (w .-= β[j-1] .* view(V, :, j - 1))
        for i in 1:j
            w .-= dot(view(V, :, i), w) .* view(V, :, i)
        end
        β[j] = norm(w)
        if j == k || β[j] < 1e-10
            m = j; break
        end
        V[:, j+1] = w / β[j]
    end
    E = eigen(SymTridiagonal(α[1:m], β[1:m-1]))
    ψ = V[:, 1:m] * E.vectors[:, 1]
    V = nothing; GC.gc()                     # free the Lanczos basis now: the online runner has little memory
    return E.values[1], ψ / norm(ψ)
end

L, N = 8, 4
# ---- validation 1: U = 0 against free fermions, both boundary conditions ----
εp = sort(-2cos.(2π .* (0:L-1) ./ L)); εa = sort(-2cos.(2π .* ((0:L-1) .+ 0.5) ./ L))
for (bc, ε, name) in ((1, εp, "periodic"), (-1, εa, "antiperiodic"))
    E0, _ = lanczos_ground(hubbard(L, N, N, 0.0; bc)[1])
    println("U = 0, ", rpad(name, 12), ": ED ", fix(E0, 10), "   free fermions 2 × Σ lowest 4 levels ", fix(2sum(ε[1:N]), 10))
end
println("dimension of the (4,4) sector: ", binomial(L, N)^2, "; from here on: antiperiodic (closed shell)")

# ---- validation 2: large U against the Heisenberg ring ----
function heisenberg(L)                        # H = Σ S_i·S_{i+1} on the S^z = 0 sector
    st = configs(L, L ÷ 2); idx = Dict(s => k for (k, s) in enumerate(st)); D = length(st)
    H = zeros(D, D)
    for (c, s) in enumerate(st), k in 0:L-1
        k1 = mod(k + 1, L)
        same = ((s >> k) & 1) == ((s >> k1) & 1)
        H[c, c] += same ? 0.25 : -0.25
        same || (H[idx[s ⊻ (1 << k) ⊻ (1 << k1)], c] += 0.5)      # spin flip: (S⁺S⁻ + S⁻S⁺)/2
    end
    return eigmin(Symmetric(H))
end
Eh = heisenberg(L)
println("Heisenberg ring, L = 8: E = ", fix(Eh, 6), "  (", fix(Eh / L, 6), " per site)")
for U in (20.0, 40.0)
    HU, = hubbard(L, N, N, U)
    EU, _ = lanczos_ground(HU)
    J = 4 / U
    println("U = ", U, ": ED ", fix(EU, 5), "   Heisenberg limit J(E_H - L/4) = ", fix(J * (Eh - L / 4), 5))
end

# ---- energy and double occupancy from weak to strong coupling ----
println("\n   U     E/L       double occupancy ⟨n↑n↓⟩    (U = 0 value: 1/4)")
for U in (0.0, 1.0, 2.0, 4.0, 8.0, 16.0)
    HU, ups, dns = hubbard(L, N, N, U)
    EU, ψ = lanczos_ground(HU)
    dvals = [count_ones(a & b) for a in ups for b in dns]          # same ordering as the basis
    docc = sum(abs2.(ψ) .* dvals) / L
    println(lpad(U, 5), "  ", rpad(fix(EU / L, 5), 9), "  ", fix(docc, 5))
end

# ---- spin correlations at U = 8 ----
H8, ups, dns = hubbard(L, N, N, 8.0)
E8, ψ8 = lanczos_ground(H8)
p = abs2.(ψ8)
sz(a, b, r) = 0.5 * (((a >> r) & 1) - ((b >> r) & 1))
corr = [sum(p[k] * sz(a, b, 0) * sz(a, b, r) for (k, (a, b)) in enumerate(((a, b) for a in ups for b in dns))) for r in 0:L-1]
println("\n⟨S^z_0 S^z_r⟩ at U = 8: ", fix.(corr, 4))
println("sum over r: ", fix(sum(corr), 10), "  (total S^z = 0)")

# ---- the charge gap ----
println("\n   U    charge gap Δ_c = E(N+1) + E(N-1) - 2E(N)")
for U in (0.0, 2.0, 4.0, 8.0)
    Ehalf, _ = lanczos_ground(hubbard(L, N, N, U)[1])
    Eplus, _ = lanczos_ground(hubbard(L, N + 1, N, U)[1])
    Eminus, _ = lanczos_ground(hubbard(L, N - 1, N, U)[1])
    println(lpad(U, 5), "   ", fix(Eplus + Eminus - 2Ehalf, 4))
end
```

**Results.**

- **Validation.** The (4, 4) sector has 4900 states. At U = 0 the ED energy matches twice the sum of the four lowest free-fermion levels for both periodic and antiperiodic boundaries, to all printed digits, which validates the hopping terms and the Jordan–Wigner signs. The rest of the project uses antiperiodic boundaries, for which the U = 0 ground state is a non-degenerate closed shell (challenge question 2). The 8-site Heisenberg ring has E ≈ −3.6511 (−0.456 per site, approaching the Bethe-ansatz value 1/4 − ln 2 ≈ −0.443 of the infinite chain), and at U = 20 and 40 the Hubbard energy approaches J(E_H − L/4) ever more closely, as the strong-coupling expansion predicts (the difference shrinks like t⁴/U³).
- **Energy and double occupancy.** E/L rises from about −1.31 at U = 0 towards zero, and the double occupancy falls from exactly 1/4 at U = 0 (uncorrelated electrons: each spin is present with probability ½) to about 1 % at U = 16, as the repulsion suppresses doubly occupied sites.
- **Spin correlations.** ⟨S^z_0 S^z_r⟩ alternates in sign: positive on site 0 itself, negative for nearest neighbours, positive for next-nearest, decaying with distance. This is antiferromagnetic order in its quantum, fluctuating, one-dimensional form. The sum over r vanishes because the total S^z is zero in this sector.
- **Charge gap.** At U = 0 the value 1.53 is only the finite ring's level spacing at the Fermi level, which vanishes as L → ∞. With U the gap grows steadily (5.1 at U = 8), and at large U it approaches U − 4t: adding an electron to a half-filled band costs the repulsion U minus the kinetic energy gained, which is the Mott insulator. (In the infinite 1D chain any U > 0 opens a gap, as Lieb and Wu showed; on 8 sites finite-size effects blur that statement at small U.)

**Line by line.**

- `hop` is the exercise's `apply_hop`, returning a zero sign instead of `nothing` so that it stays type-stable (Module 15).
- `hubbard` enumerates the sector as pairs (up configuration, down configuration) in up-major order. Lookup dictionaries map each configuration to its index in its species' list, so the basis index of a pair is computed in O(1). The interaction is diagonal: `count_ones(a & b)` counts doubly occupied sites. Each up or down hop produces one off-diagonal entry with its sign; the triplets are assembled into a `SparseMatrixCSC` in one call (Module 24).
- `lanczos_ground` keeps the Lanczos vectors (only 80 × 4900 numbers here) to reorthogonalise and to rebuild the ground-state vector from the tridiagonal eigenvector. It stops early if the Krylov space is exhausted (β ≈ 0), which happens for tiny sectors. The explicit `GC.gc()` returns memory promptly between the many diagonalizations, which matters only on memory-constrained machines such as the online runner.
- The Heisenberg Hamiltonian in the S^z = 0 sector uses bits for spin up/down: aligned neighbours contribute +¼, anti-aligned ones −¼ and a spin flip with amplitude ½. It is small enough (70 states) for a dense `eigmin`.
- The double occupancy is the expectation value of a diagonal operator, Σ|ψ_k|²·(number of doubly occupied sites in state k)/L. Equivalently, by the Hellmann–Feynman theorem, it is (1/L)·dE/dU, which you can check by finite differences of the energies.
- The spin correlation is diagonal in this basis too: S^z_r = (n_r↑ − n_r↓)/2.
- The charge gap needs ground states of three sectors with different particle numbers, each built by the same `hubbard` function.
:::
