---
title: Random Numbers, Statistics and Monte Carlo
part: Part IV · Scientific Computing
focus: ★★★ Essential
time: 9 h
summary: The Random standard library — generators (Xoshiro, MersenneTwister), seeding and reproducibility, rand/randn/randexp/shuffle; sampling other distributions by inversion, rejection and Box–Muller; the Statistics library (mean, var, median, quantile, cov, cor) and numerically stable one-pass statistics; error bars, the central limit theorem and the bootstrap; Monte Carlo integration, its 1/√N law and variance reduction by importance sampling; Markov chain Monte Carlo with the Metropolis algorithm, autocorrelation and binning analysis. Project: the two-dimensional Ising model — magnetisation, energy and specific heat across the phase transition, with honest error bars.
---

Randomness is a tool: Monte Carlo methods use random samples to estimate integrals, simulate physical systems and quantify uncertainty. Done well, the answer comes with an **error bar** you can trust. Done carelessly, it comes with a hidden bias. This module covers both the machinery (generators, distributions, statistics) and the discipline (seeds, error estimates, correlations).

## 22.1 Random number generators

`rand()` returns a `Float64` uniform on [0, 1), using a **pseudo-random number generator**: a deterministic algorithm whose output passes statistical tests for randomness. Julia's default is **Xoshiro256++**, which is fast, has a period of 2²⁵⁶ − 1, and is *task-local*: every task has its own stream (Module 18). The `Random` standard library adds everything else.

```julia
using Random
Random.seed!(42)                       # make the default generator reproducible
println(rand(), "  ", rand(1:6), "  ", rand(3))
rng = Xoshiro(2024)                    # an explicit generator object: pass it around
println(rand(rng, 2, 3))               # a 2×3 matrix of uniforms
println(randn(rng, 3))                 # standard normal
println(randexp(rng))                  # exponential with mean 1
println(rand(rng, ["red", "green", "blue"]), "  ", rand(rng, Bool))
println(shuffle(rng, 1:8), "  ", randperm(rng, 5))
a = Xoshiro(7); b = Xoshiro(7)
println("same seed, same stream: ", rand(a, 4) == rand(b, 4))
```

Two practices make results reproducible: **seed explicitly**, and **pass a generator** (`rng`) as an argument to every function that draws random numbers, rather than relying on the global one. Then a test can supply a fixed `Xoshiro(seed)`, and parallel code can give each chunk its own generator (Module 18).

Note that the exact numbers produced by a given seed may change between Julia versions; only the statistical properties are guaranteed. Store seeds *and* the Julia version with your results, or store the random inputs themselves when bit-for-bit reproducibility matters.

## 22.2 Sampling from other distributions

Every distribution can be built from uniforms. Three classical methods:

- **Inversion:** if U is uniform on (0, 1) and F is a cumulative distribution function, then F⁻¹(U) has distribution F. For the exponential, F⁻¹(u) = −ln(1 − u)/λ.
- **Rejection:** to sample a density p(x) ≤ M·g(x), draw x from g and accept it with probability p(x)/(M·g(x)). The acceptance rate is 1/M.
- **Transformations:** Box–Muller turns two uniforms into two independent normals: √(−2 ln U₁)·(cos 2πU₂, sin 2πU₂).

```julia
using Random, Statistics
rng = Xoshiro(1)
n = 200_000
# inversion: exponential with rate λ = 2
λ = 2.0
expo = [-log(1 - rand(rng)) / λ for _ in 1:n]
println("exponential: mean ", round(mean(expo); digits=4), " (1/λ = 0.5), var ", round(var(expo); digits=4), " (1/λ² = 0.25)")
# Box–Muller
function box_muller(rng)
    u1, u2 = rand(rng), rand(rng)
    r = sqrt(-2log(1 - u1))                # 1 - u1 avoids log(0)
    return r * cos(2π * u2), r * sin(2π * u2)
end
z = reduce(vcat, [collect(box_muller(rng)) for _ in 1:n÷2])
println("Box–Muller: mean ", round(mean(z); digits=4), ", std ", round(std(z); digits=4),
        ", P(|z| < 1.96) = ", round(mean(abs.(z) .< 1.96); digits=4), " (0.95)")
# rejection: the semicircle density p(x) = (2/π) sqrt(1 - x²) on [-1, 1], proposal uniform g = 1/2, M = 4/π
function semicircle(rng)
    while true
        x = 2rand(rng) - 1
        rand(rng) < sqrt(1 - x^2) && return x      # p / (M g) = sqrt(1 - x²)
    end
end
s = [semicircle(rng) for _ in 1:n]
println("semicircle: var ", round(var(s); digits=4), " (exact 1/4), acceptance rate π/4 = ", round(π / 4; digits=4))
```

The semicircle is the eigenvalue density of large random symmetric matrices (Wigner's law); you can test the sampler against `eigvals` of a random matrix. For the common distributions in real work, use **Distributions.jl**, which provides sampling, densities, quantiles and fitting for hundreds of them.

## 22.3 Descriptive statistics

The `Statistics` standard library provides `mean`, `median`, `var`, `std`, `quantile`, `cov` and `cor`, all of which take a `dims` keyword for matrices. `var` and `std` use the unbiased n − 1 denominator by default (`corrected=false` gives n).

```julia
using Statistics, Random
rng = Xoshiro(3)
x = randn(rng, 1000)
y = 2 .* x .+ 0.5 .* randn(rng, 1000)
println("mean ", round(mean(x); digits=3), "  median ", round(median(x); digits=3),
        "  std ", round(std(x); digits=3), "  quartiles ", round.(quantile(x, [0.25, 0.75]); digits=3))
println("cov(x, y) = ", round(cov(x, y); digits=3), "   cor(x, y) = ", round(cor(x, y); digits=3))
M = [x y]                                     # one variable per column
println("column means: ", round.(vec(mean(M; dims=1)); digits=3), "   cor(M)[1, 2] = ", round(cor(M)[1, 2]; digits=3))
```

Computing a variance as mean(x²) − mean(x)² in one pass is a numerical trap: when the mean is large compared with the spread, the two terms are nearly equal and the subtraction cancels all the significant digits.

```julia
using Statistics
x = 1e9 .+ [4.0, 7.0, 13.0, 16.0]         # variance 30 about a mean of 1e9 + 10
naive = (sum(abs2, x) - sum(x)^2 / length(x)) / (length(x) - 1)
function welford(xs)                       # one pass, numerically stable (Module 16's project)
    n, m, M2 = 0, 0.0, 0.0
    for v in xs
        n += 1
        d = v - m
        m += d / n
        M2 += d * (v - m)
    end
    return M2 / (n - 1)
end
println("naive one-pass: ", naive, "    Welford: ", welford(x), "    Statistics.var: ", var(x))
```

## 22.4 Error bars and the bootstrap

An estimate without an error bar is of limited use. For the mean of N **independent** samples, the central limit theorem says the estimate is approximately normal with standard deviation σ/√N: the **standard error**. Quadrupling the data halves the error.

```julia
using Statistics, Random
rng = Xoshiro(5)
truth = 1.0                                     # mean of the exponential distribution with rate 1
for N in (100, 400, 1600, 6400)
    means = [mean(randexp(rng, N)) for _ in 1:2000]       # 2000 repeated experiments
    one = randexp(rng, N)
    println("N = ", lpad(N, 4), ": spread of the means ", rpad(round(std(means); digits=4), 7),
            " ≈ σ/√N = ", rpad(round(1 / sqrt(N); digits=4), 7),
            "   one experiment's estimate: ", round(std(one) / sqrt(N); digits=4))
end
```

The spread of the estimate over many repeated experiments matches σ/√N, and a single experiment can estimate it from its own data as `std(x)/sqrt(N)`. That is the error bar to report.

For statistics other than the mean (a median, a ratio, a fitted parameter) there may be no simple formula. The **bootstrap** estimates the uncertainty by resampling: draw N values *with replacement* from your N data points, recompute the statistic, repeat many times, and use the spread of the results. It needs nothing but the data and a computer.

:::quiz single
A Monte Carlo estimate with 10⁶ independent samples has a standard error of 0.004. How many samples do you need for a standard error of 0.001?
- [ ] 2 × 10⁶
- [ ] 4 × 10⁶
- [x] 1.6 × 10⁷
- [ ] 10⁹
> The standard error scales as 1/√N, so reducing it by a factor 4 needs 4² = 16 times as many samples. This slow convergence is the main weakness of Monte Carlo methods, and the reason variance reduction is worth so much.
:::

## 22.5 Monte Carlo integration

To estimate I = ∫ f(x) dx over a region of volume V, average f at N uniform random points and multiply by V. The error is σ_f·V/√N, **independent of the dimension**: in 1D, Simpson's rule wins easily, but in 10 or 100 dimensions a grid is hopeless (10 points per axis in 100 dimensions is 10¹⁰⁰ points) and Monte Carlo is the only option.

The error can be reduced not only by more samples but by a smaller σ. **Importance sampling** draws x from a density g that resembles |f| and averages f(x)/g(x), which has a much smaller variance when g is a good match:

```julia
using Statistics, Random
rng = Xoshiro(11)
f(x) = exp(-50 * (x - 0.3)^2)                  # a narrow bump on [0, 1]
exact = sum(f((k - 0.5) / 10^6) for k in 1:10^6) / 10^6    # a fine midpoint rule as the reference
N = 100_000
# plain Monte Carlo: x uniform on [0, 1]
v = f.(rand(rng, N))
println("uniform:    ", round(mean(v); digits=6), " ± ", round(std(v) / sqrt(N); sigdigits=2))
# importance sampling: x from a normal centred at 0.3 with σ = 0.12 (density g), rejecting x outside [0, 1]
g(x) = exp(-(x - 0.3)^2 / (2 * 0.12^2)) / (0.12 * sqrt(2π))
xs = 0.3 .+ 0.12 .* randn(rng, N)
w = [0 <= x <= 1 ? f(x) / g(x) : 0.0 for x in xs]
println("importance: ", round(mean(w); digits=6), " ± ", round(std(w) / sqrt(N); sigdigits=2))
println("exact:      ", round(exact; digits=6))
```

Both estimates agree with the exact value to within about two error bars, as honest estimates should (deviations of 1–2 standard errors are normal), but importance sampling's error is about six times smaller with the same number of samples, equivalent to tens of times more uniform samples. The ideal g is proportional to |f| itself, which would give zero variance; in practice you choose a g that is easy to sample and roughly the right shape.

## 22.6 Markov chain Monte Carlo

Often we need samples from a distribution p(x) known only up to a normalising constant, such as the Boltzmann weight e^(−E(x)/T) of a physical system with 10⁴ variables. **Markov chain Monte Carlo** builds a random walk whose long-run distribution is p. The **Metropolis** algorithm:

1. from the current state x, propose x′ by a small random change;
2. accept with probability min(1, p(x′)/p(x)); otherwise stay at x (and count x again).

Only *ratios* of p appear, so the normalisation is never needed. The price: successive samples are **correlated**, so N samples carry less information than N independent ones.

```julia
using Statistics, Random
rng = Xoshiro(21)
logp(x) = -x^4 / 4 + x^2                    # a double-well density ∝ exp(x² - x⁴/4)
function chain(logp, x, n, step, rng)
    xs = Vector{Float64}(undef, n); acc = 0
    lp = logp(x)
    for i in 1:n
        y = x + step * (2rand(rng) - 1)
        ly = logp(y)
        if log(rand(rng)) < ly - lp          # compare in logs: no overflow, no normalisation
            x, lp = y, ly; acc += 1
        end
        xs[i] = x
    end
    return xs, acc / n
end
function autocorr_time(x; maxlag=2000)
    m, v = mean(x), var(x)
    τ = 0.5
    for k in 1:maxlag
        ρ = sum((x[i] - m) * (x[i+k] - m) for i in 1:length(x)-k) / ((length(x) - k) * v)
        ρ < 0.05 && break
        τ += ρ
    end
    return τ
end
for step in (0.1, 1.0, 3.0, 20.0)
    xs, rate = chain(logp, 0.0, 200_000, step, rng)
    println("step ", rpad(step, 5), " acceptance ", rpad(round(rate; digits=2), 5), " ⟨x²⟩ = ", rpad(round(mean(xs .^ 2); digits=3), 6),
            " integrated autocorrelation time ≈ ", round(autocorr_time(xs); digits=1))
end
```

The step size matters. Tiny steps are almost always accepted but the walk moves slowly (long autocorrelation); huge steps are almost always rejected and the chain sits still. A moderate step, here with an acceptance rate around 50 %, decorrelates fastest. (Rules of thumb quote 25–50 %; the best value depends on the problem.) The **integrated autocorrelation time** τ says how many steps make one effectively independent sample: the true error bar of the mean is √(2τ) times the naive σ/√N. For the tiny step the chain hasn't even crossed between the two wells often enough, and its ⟨x²⟩ is noticeably off.

A robust way to get honest error bars from correlated data is **binning** (blocking): average the chain over blocks of length b, and compute the standard error of the block means. As b grows past the correlation time, the blocks become independent and the error estimate rises to a plateau, which is the correct error bar. You'll use this in the project.

:::quiz multi
Which statements are true? (Select all that apply.)
- [x] the Metropolis algorithm needs the target density only up to a constant factor
- [ ] successive Metropolis samples are independent, so the error of the mean is σ/√N
- [x] a very small proposal step gives a high acceptance rate but slow exploration
- [x] passing an explicit `rng` to functions makes their results reproducible and testable
- [ ] Monte Carlo integration error grows exponentially with the dimension
> Only ratios p(x′)/p(x) enter. MCMC samples are correlated, so the error is larger by √(2τ). Tiny steps random-walk slowly. Explicit generators can be seeded by the caller. The Monte Carlo error σ/√N doesn't depend on the dimension directly (although σ may).
:::

## Exercises

:::exercise A bootstrap confidence interval
Write `bootstrap_ci(rng, data, stat; B=2000, level=0.95)` that returns a tuple `(estimate, lo, hi)`: the statistic `stat(data)` of the original data, and the lower and upper percentile bounds of a bootstrap confidence interval — compute `stat` on `B` resamples (each of `length(data)` values drawn **with replacement** using `rng`), then take the `(1 - level)/2` and `(1 + level)/2` quantiles of the `B` results. Use only `rng` for randomness so results are reproducible.

```julia starter
using Statistics, Random
function bootstrap_ci(rng, data, stat; B=2000, level=0.95)
    est = stat(data)
    s = std(data) / sqrt(length(data))
    return est, est - 2s, est + 2s
end
```

```julia solution
using Statistics, Random
function bootstrap_ci(rng, data, stat; B=2000, level=0.95)
    n = length(data)
    buf = similar(data)                          # reused for every resample
    reps = Vector{Float64}(undef, B)
    for b in 1:B
        for i in 1:n
            buf[i] = data[rand(rng, 1:n)]        # sampling with replacement
        end
        reps[b] = stat(buf)
    end
    α = (1 - level) / 2
    return stat(data), quantile(reps, α), quantile(reps, 1 - α)
end
```

```julia tests
using Statistics, Random
data = randexp(Xoshiro(1), 400)
est, lo, hi = bootstrap_ci(Xoshiro(2), data, median)
@check_close est median(data) tol=1e-12
@check lo < est < hi
@check 0.08 < hi - lo < 0.35                            # width close to the theoretical ≈ 0.19
@check bootstrap_ci(Xoshiro(2), data, median) == (est, lo, hi)                  # reproducible
r1 = bootstrap_ci(Xoshiro(3), data, mean; level=0.5)
r2 = bootstrap_ci(Xoshiro(3), data, mean; level=0.99)
@check (r1[3] - r1[2]) < (r2[3] - r2[2])
# coverage: the 90 % interval for the mean should contain the true mean (1.0) about 90 % of the time
rng = Xoshiro(4)
hits = count(1:200) do _
    _, l, h = bootstrap_ci(rng, randexp(rng, 60), mean; B=400, level=0.9)
    l <= 1.0 <= h
end
@check 160 <= hits <= 196
check_done()
```

**Line by line.** Each of the `B` resamples fills the reusable buffer with `n` values chosen uniformly at random from the data, with replacement, so some values appear several times and others not at all. The statistic of each resample is stored, and the interval is read off the empirical quantiles of those `B` values: the **percentile bootstrap**. The coverage test repeats the whole procedure on 200 fresh datasets and checks that the 90 % interval contains the true mean in roughly 90 % of them, which is the property a confidence interval promises (for small, skewed samples the percentile method undercovers slightly, hence the tolerance). The starter assumes the normal approximation for the mean, which is wrong for a median and ignores `B`, `level` and `rng` altogether.
:::

:::exercise Binning analysis for correlated data
Write `binning_error(x)` that estimates the standard error of the mean of a correlated series `x`. Repeatedly halve the series by averaging neighbouring pairs (drop a trailing odd element); at each level ℓ, compute the naive standard error `std(level_data) / sqrt(length(level_data))`. Stop when fewer than 32 values remain. Return the **largest** naive error seen over all levels (including level 0, the raw data), which approximates the plateau for well-converged series.

```julia starter
using Statistics
binning_error(x) = std(x) / sqrt(length(x))
```

```julia solution
using Statistics
function binning_error(x)
    y = collect(float.(x))
    best = std(y) / sqrt(length(y))
    while length(y) >= 64                          # after halving at least 32 remain
        m = length(y) ÷ 2
        y = [(y[2i-1] + y[2i]) / 2 for i in 1:m]   # block averages of pairs
        best = max(best, std(y) / sqrt(length(y)))
    end
    return best
end
```

```julia tests
using Statistics, Random
rng = Xoshiro(9)
iid = randn(rng, 2^14)
@check_close binning_error(iid) 1 / sqrt(2^14) tol=0.0025
# an AR(1) process x_t = ρ x_{t-1} + noise has τ = (1+ρ)/(2(1-ρ)); with ρ = 0.9 the error is √(2τ) ≈ 4.36 times the naive one
function ar1(rng, n, ρ)
    x = zeros(n)
    for t in 2:n
        x[t] = ρ * x[t-1] + sqrt(1 - ρ^2) * randn(rng)
    end
    return x
end
x = ar1(rng, 2^16, 0.9)
naive = std(x) / sqrt(length(x))
ratio = binning_error(x) / naive
@check 3.4 < ratio < 5.2
@check binning_error([1.0, 2.0, 3.0, 4.0]) ≈ std([1.0, 2.0, 3.0, 4.0]) / 2
@check binning_error(1:1000) > std(1:1000) / sqrt(1000)                 # a trend looks strongly correlated
check_done()
```

**Line by line.** Averaging neighbouring pairs gives a series half as long whose elements are block means over 2, 4, 8, … original samples. For independent data the naive error is the same at every level; for correlated data the naive error at level 0 is too small, and it grows with the block length until the blocks are longer than the correlation time, then levels off. Returning the maximum is a simple estimate of that plateau. Stopping at 32 values avoids levels where `std` itself is too noisy. For the AR(1) test, the theoretical τ = (1 + ρ)/(2(1 − ρ)) = 9.5 gives a correction factor √(2τ) ≈ 4.36. The starter is the naive error, which underestimates the true uncertainty of correlated data by that factor.
:::

## Challenge questions

**1.** Two students run the same Monte Carlo simulation with `Random.seed!(1234)` on different Julia versions and get slightly different numbers. Is one of them wrong?

:::answer Answer
No. Julia guarantees the statistical quality of its generators, not the exact stream for a given seed across versions: the default algorithm (now Xoshiro256++, previously MersenneTwister) and the algorithms that turn raw bits into `Float64`s, normals or ranges have changed between versions. Both results are valid samples; they should agree within their error bars. For exact reproducibility, record the Julia version (and package versions in a Manifest, Module 12), or use a generator package with stream stability guarantees such as StableRNGs.jl in tests.
:::

**2.** A Metropolis simulation reports ⟨E⟩ = −1.412 ± 0.001 using σ/√N with N = 10⁶ sweeps. A colleague says the error bar is too small. How would you check, and what is the likely true error bar if the integrated autocorrelation time is 50 sweeps?

:::answer Answer
Successive MCMC samples are correlated, so the effective number of independent samples is N/(2τ) = 10⁶/100 = 10⁴, and the true standard error is √(2τ) = 10 times the naive one: about ±0.01. Check with a binning analysis (the error estimate rises with the bin length to a plateau about 10 times higher) or by computing τ from the autocorrelation function, and by running independent chains from different seeds to see whether they agree within the claimed errors.
:::

**3.** Why do Monte Carlo methods beat grid-based quadrature in high dimensions, and what limits them there?

:::answer Answer
A product grid with m points per axis needs mᵈ points, and a rule of order p has error O(m⁻ᵖ) = O(N^(−p/d)) for N points, which becomes useless as d grows. Monte Carlo's error σ/√N has no explicit dependence on d. What limits it is the variance σ²: in high dimensions the integrand is often concentrated in a tiny part of the domain (like the volume of a ball inside a cube, Module 18's project), so σ is huge relative to the mean. Importance sampling, MCMC and quasi-Monte Carlo (low-discrepancy sequences) address that.
:::

## Module project: the two-dimensional Ising model

**Goal.** On an L×L square lattice with periodic boundaries, each site carries a spin sᵢ = ±1, and the energy is E = −J Σ⟨ij⟩ sᵢsⱼ over nearest-neighbour pairs (J = 1). In the thermodynamic limit, Onsager's exact solution gives a phase transition at T_c = 2/ln(1 + √2) ≈ 2.269: below it the spins align spontaneously (a ferromagnet), above it they are disordered. Simulate it with single-spin-flip Metropolis:

1. implement a **sweep** (L² attempted flips) using a precomputed table of acceptance probabilities, since the energy change of a flip can only be −8, −4, 0, 4 or 8;
2. measure the mean energy per spin, the mean |magnetisation| per spin and the specific heat C = (⟨E²⟩ − ⟨E⟩²)/(T²L²) at temperatures from 1.5 to 3.5, after discarding equilibration sweeps;
3. give every measurement an error bar from a binning analysis, and report the autocorrelation-corrected errors;
4. compare with the exact energy per spin at T = T_c (−√2 ≈ −1.414 in the infinite lattice) and locate the specific-heat peak.

:::answer Full solution with line-by-line explanation
```julia
using Random, Statistics
fix(x, d) = round(x; digits=d)          # fixed decimals, for printing
sig(x, d) = round(x; sigdigits=d)       # significant digits

function sweep!(s::Matrix{Int8}, prob::NTuple{5,Float64}, rng)
    L = size(s, 1)
    @inbounds for _ in 1:L^2
        i, j = rand(rng, 1:L), rand(rng, 1:L)
        nb = s[mod1(i + 1, L), j] + s[mod1(i - 1, L), j] + s[i, mod1(j + 1, L)] + s[i, mod1(j - 1, L)]
        ΔE = 2 * s[i, j] * nb                       # one of -8, -4, 0, 4, 8
        if ΔE <= 0 || rand(rng) < prob[(ΔE ÷ 4) + 3]  # index 4 ↔ ΔE = 4, index 5 ↔ ΔE = 8
            s[i, j] = -s[i, j]
        end
    end
    return s
end
function energy_mag(s)
    L = size(s, 1)
    E = 0
    @inbounds for j in 1:L, i in 1:L
        E -= s[i, j] * (s[mod1(i + 1, L), j] + s[i, mod1(j + 1, L)])   # each bond counted once
    end
    return E, sum(Int, s)
end
function binning_error(x)
    y = collect(float.(x)); best = std(y) / sqrt(length(y))
    while length(y) >= 64
        y = [(y[2i-1] + y[2i]) / 2 for i in 1:length(y)÷2]
        best = max(best, std(y) / sqrt(length(y)))
    end
    return best
end

function simulate(L, T; nequil=2000, nmeas=2^13, rng=Xoshiro(1))
    s = ones(Int8, L, L)                            # start ordered
    prob = ntuple(k -> exp(-4 * (k - 3) / T), 5)    # Boltzmann factors for ΔE = 4(k - 3)
    for _ in 1:nequil
        sweep!(s, prob, rng)
    end
    Es = Vector{Float64}(undef, nmeas); Ms = similar(Es)
    for n in 1:nmeas
        sweep!(s, prob, rng)
        E, M = energy_mag(s)
        Es[n] = E; Ms[n] = abs(M)
    end
    N = L^2
    e, m = mean(Es) / N, mean(Ms) / N
    C = var(Es; corrected=false) / (T^2 * N)
    # error of C by binning the samples into 16 blocks and taking the spread of block estimates
    blocks = [var(Es[k:k+nmeas÷16-1]; corrected=false) / (T^2 * N) for k in 1:nmeas÷16:nmeas]
    dC = std(blocks) / sqrt(length(blocks))
    de, dm = binning_error(Es) / N, binning_error(Ms) / N
    naive_e = std(Es) / sqrt(nmeas) / N
    return (; e, de, m, dm, C, dC, τ=0.5 * (de / naive_e)^2)
end

Tc = 2 / log(1 + sqrt(2))
L = 16
println("L = ", L, ", T_c = ", fix(Tc, 4))
println("    T     E/N                |M|/N             C                τ_E")
results = []
for T in (1.5, 2.0, 2.2, 2.269, 2.35, 2.5, 3.0, 3.5)
    r = simulate(L, T)
    push!(results, (T, r))
    println(rpad(T, 7), rpad(fix(r.e, 4), 8), "± ", rpad(fix(r.de, 4), 8), rpad(fix(r.m, 4), 7), "± ", rpad(fix(r.dm, 4), 8),
            rpad(fix(r.C, 3), 6), "± ", rpad(fix(r.dC, 3), 8), fix(r.τ, 1))
end
Tpk, rpk = results[argmax([r.C for (T, r) in results])]
println("\nspecific heat peak among these temperatures: T = ", Tpk, " (C = ", fix(rpk.C, 2), ")")
rc = simulate(L, Tc; rng=Xoshiro(99))
println("E/N at T_c: ", fix(rc.e, 4), " ± ", fix(rc.de, 4), "  (infinite lattice: ", fix(-sqrt(2), 4), "; finite-size corrections are O(1/L))")
println("independent run with another seed agrees: |ΔE/N| = ", fix(abs(rc.e - results[4][2].e), 4),
        " vs combined error ", fix(hypot(rc.de, results[4][2].de), 4))
```

**Results.** At T = 1.5 the lattice is almost fully magnetised (|M|/N ≈ 0.99) and E/N ≈ −1.95, close to the ground-state value −2. Above T_c the magnetisation collapses toward zero (it isn't exactly zero on a finite lattice, because |M| fluctuates) and the energy rises toward 0. The specific heat peaks near T ≈ 2.27–2.35: on a finite lattice the divergence of the infinite system becomes a finite, slightly shifted peak that sharpens as L grows. At T_c the energy per spin is about −1.45, a little below −√2, consistent with the O(1/L) finite-size correction; two runs with different seeds agree within their error bars. The autocorrelation times are 2–5 sweeps away from T_c but grow to 10–20 sweeps near it: **critical slowing down**. The naive error bars there would be too small by a factor of 4 to 6.

**Line by line.**

- Spins are `Int8` in a `Matrix`, 256 bytes for L = 16, which stays in the L1 cache. `mod1` wraps indices periodically.
- A flip changes the energy by ΔE = 2sᵢ·Σ neighbours ∈ {−8, −4, 0, 4, 8}. Moves with ΔE ≤ 0 are always accepted; for ΔE = 4 and 8 the Boltzmann factors are precomputed in a tuple indexed by ΔE/4 + 3, so the inner loop never calls `exp`.
- Each site is chosen at random; L² attempts make one sweep, the natural unit of Monte Carlo time.
- Starting from the ordered state and discarding 2000 sweeps lets the system equilibrate; near T_c a cold start equilibrates faster than a random one.
- `energy_mag` counts each bond once by looking only right and down.
- The energy and magnetisation errors come from the binning analysis of the exercise. The specific heat is a variance, so its error is estimated from the scatter of 16 block estimates instead.
- τ is recovered from the ratio of the binned to the naive error, (de/naive)² = 2τ, which shows how strongly correlated the chain is at each temperature. Near the transition, cluster algorithms (Wolff, Swendsen–Wang) beat single-spin flips by flipping whole correlated domains at once.
:::
