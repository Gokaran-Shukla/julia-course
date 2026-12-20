---
title: Numerical Methods
part: Part IV · Scientific Computing
focus: ★★★ Essential
time: 9 h
summary: The classical toolkit, written in generic Julia — root finding (bisection, Newton, secant, safeguarded Newton) and how fast each converges; numerical differentiation and the step-size trade-off between truncation and rounding error, plus the complex-step trick; interpolation (polynomials, Runge's phenomenon, Chebyshev nodes, the barycentric formula, cubic splines); quadrature (trapezoid, Simpson, Richardson extrapolation, adaptive Simpson, Gauss–Legendre from an eigenvalue problem); measuring convergence orders. Project: the large-amplitude pendulum — its period as an elliptic integral computed three ways, and the amplitude at which the period is 10 % longer than the small-angle value.
---

The methods in this module are a century old or more, and production libraries implement them better than you will (Roots.jl, QuadGK.jl, Interpolations.jl, …). Writing them yourself is still worth it: you learn what can go wrong, how to measure **convergence order**, and how Julia's generic functions let one implementation work for `Float64`, `BigFloat`, complex numbers and dual numbers alike.

A theme runs through every section: a numerical method has a **truncation error** (from the approximation, shrinking as you refine) and a **rounding error** (from floating point, often growing as you refine). Good numerics means knowing which one dominates.

## 20.1 Root finding

To solve f(x) = 0 for one variable:

- **Bisection** keeps a bracket [a, b] with f(a) and f(b) of opposite sign and halves it. It always converges (for continuous f), gaining one bit per step: **linear** convergence.
- **Newton's method** x ← x − f(x)/f′(x) roughly doubles the number of correct digits per step near a simple root: **quadratic** convergence. But it needs f′, and from a bad start it can diverge or cycle.
- **The secant method** replaces f′ by the slope through the last two points. Its order is the golden ratio φ ≈ 1.618, and it needs one function evaluation per step instead of Newton's two.

```julia
function bisect(f, a, b; tol=1e-14)
    fa = f(a)
    sign(fa) == sign(f(b)) && throw(ArgumentError("f(a) and f(b) must differ in sign"))
    steps = 0
    while b - a > tol * max(1, abs(a))
        m = (a + b) / 2
        fm = f(m)
        steps += 1
        if sign(fm) == sign(fa)
            a, fa = m, fm
        else
            b = m
        end
    end
    return (a + b) / 2, steps
end

function newton(f, df, x; tol=1e-14, maxiter=50)
    for k in 1:maxiter
        dx = f(x) / df(x)
        x -= dx
        abs(dx) < tol * max(1, abs(x)) && return x, k
    end
    error("Newton did not converge")
end

function secant(f, x0, x1; tol=1e-14, maxiter=100)
    f0, f1 = f(x0), f(x1)
    for k in 1:maxiter
        x2 = x1 - f1 * (x1 - x0) / (f1 - f0)
        abs(x2 - x1) < tol * max(1, abs(x2)) && return x2, k
        x0, f0, x1, f1 = x1, f1, x2, f(x2)
    end
    error("secant did not converge")
end

f(x) = x^3 - 2x - 5          # Wallis's example; root near 2.0946
df(x) = 3x^2 - 2
for (name, (r, k)) in (("bisection", bisect(f, 2, 3)), ("Newton", newton(f, df, 2.0)), ("secant", secant(f, 2.0, 3.0)))
    println(rpad(name, 10), " root = ", r, "   steps: ", k)
end
```

Bisection takes about 47 halvings to pin the root to 14 digits (2⁻⁴⁷ ≈ 7·10⁻¹⁵); Newton and the secant method take a handful of steps. You can watch Newton's quadratic convergence by printing the error at each step: the exponent roughly doubles.

```julia
f(x) = x^3 - 2x - 5
df(x) = 3x^2 - 2
root = big"2.094551481542326591482386540579302963857306105628239180304128529045312189983483667146267281777157757860"
setprecision(BigFloat, 256) do
    x = big"2.0"
    for k in 1:5
        x -= f(x) / df(x)
        println("step ", k, ":  error ≈ 10^", round(Int, log10(abs(x - root))))
    end
end
```

The error exponents go roughly −2, −5, −10, −20, −40, −80: each step squares the error. (We used `BigFloat`, Module 2, so the digits aren't capped at 16; the same `f` works because it is generic.)

### Measuring convergence order

If eₖ₊₁ ≈ C·eₖᵖ, then p ≈ log(eₖ₊₁/eₖ)/log(eₖ/eₖ₋₁). Estimating p from your own iterates is the best way to check that a method is implemented correctly: a Newton method that converges only linearly usually has a wrong derivative.

:::quiz single
Newton's method on f(x) = (x − 1)² starting from x = 2 converges, but slowly: the error halves each step. Why?
- [ ] Newton's method only converges quadratically for polynomials of odd degree
- [x] the root is a double root, so f′ vanishes there and the convergence drops to linear with rate ½
- [ ] the starting point is too far from the root
- [ ] floating-point rounding prevents quadratic convergence
> At a root of multiplicity m, Newton's step is x − (x−1)²/(2(x−1)) = x − (x−1)/2, so the error halves: linear convergence with rate 1 − 1/m. Quadratic convergence needs f′(root) ≠ 0. Using x ← x − m·f/f′ restores it when m is known.
:::

## 20.2 Numerical differentiation

The forward difference (f(x+h) − f(x))/h has truncation error ≈ (h/2)f″, and the central difference (f(x+h) − f(x−h))/(2h) has (h²/6)f‴. But subtracting two nearly equal numbers loses digits: the rounding error is about ε|f|/h. The total error is smallest at an intermediate h, and shrinking h further makes things *worse*.

```julia
f(x) = exp(sin(x))
fp(x) = cos(x) * exp(sin(x))             # exact derivative
x = 1.0
println("     h        forward     central    complex step")
for k in 1:2:15
    h = 10.0^-k
    fwd = (f(x + h) - f(x)) / h
    cen = (f(x + h) - f(x - h)) / (2h)
    cs = imag(f(x + im * h)) / h          # complex-step derivative
    e(d) = rpad(round(abs(d - fp(x)); sigdigits=2), 10)
    println("  1e-", lpad(k, 2), "    ", e(fwd), "  ", e(cen), "  ", e(cs))
end
```

The forward difference is best near h ≈ √ε ≈ 10⁻⁸ (about 8 correct digits), the central difference near h ≈ ε^(1/3) ≈ 10⁻⁵ (about 11 digits), and both get worse for smaller h. The last column is the **complex-step derivative**: for real-analytic f, f(x + ih) = f(x) + ihf′(x) − h²f″(x)/2 − …, so imag(f(x+ih))/h = f′(x) + O(h²) with **no subtraction** and hence no cancellation. With h = 10⁻¹⁵ it is exact to machine precision. It works because `sin` and `exp` accept complex numbers: Julia's generic code gives you this for free. (Module 23 takes the same idea further with automatic differentiation.)

## 20.3 Interpolation

Through n + 1 points there is exactly one polynomial of degree n. With **equally spaced** points, high-degree interpolation can fail badly near the ends of the interval — **Runge's phenomenon**. **Chebyshev points** xⱼ = cos(jπ/n), clustered towards the ends, cure it: for smooth functions the error then decreases geometrically with n.

The numerically stable way to evaluate the interpolating polynomial is the **barycentric formula**, p(x) = Σ wⱼfⱼ/(x − xⱼ) / Σ wⱼ/(x − xⱼ), with weights wⱼ that are simple for Chebyshev points: (−1)ʲ, halved at the two ends.

```julia
"Barycentric interpolation: nodes xs, values fs, weights ws, evaluated at x."
function bary(xs, fs, ws, x)
    num = zero(float(x)); den = zero(float(x))
    for j in eachindex(xs)
        d = x - xs[j]
        iszero(d) && return fs[j]            # x is a node
        t = ws[j] / d
        num += t * fs[j]; den += t
    end
    return num / den
end
equi_weights(n) = [(-1)^j * binomial(n, j) for j in 0:n]                   # for equally spaced nodes
cheb_weights(n) = [(-1)^j * (j == 0 || j == n ? 0.5 : 1.0) for j in 0:n]
runge(x) = 1 / (1 + 25x^2)
xx = range(-1, 1; length=2001)
println("  n     max error, equispaced    max error, Chebyshev")
for n in (5, 10, 20, 40)
    xe = range(-1, 1; length=n + 1)
    xc = [cos(j * π / n) for j in 0:n]
    ee = maximum(abs(bary(xe, runge.(xe), equi_weights(n), x) - runge(x)) for x in xx)
    ec = maximum(abs(bary(xc, runge.(xc), cheb_weights(n), x) - runge(x)) for x in xx)
    println(lpad(n, 3), "     ", rpad(round(ee; sigdigits=3), 22), "   ", round(ec; sigdigits=3))
end
```

With equally spaced nodes the error *grows* with n (to about 10⁴ at n = 40), while with Chebyshev nodes it falls steadily. For data you can't choose — measurements on a uniform grid — use low-degree pieces instead: **cubic splines**, which join cubics with continuous first and second derivatives. A natural cubic spline needs one tridiagonal solve (Module 19) for the second derivatives at the knots:

```julia
using LinearAlgebra
runge(x) = 1 / (1 + 25x^2)
struct CubicSpline{T}
    x::Vector{T}; y::Vector{T}; M::Vector{T}         # M = second derivatives at the knots
end
function CubicSpline(x::AbstractVector, y::AbstractVector)
    n = length(x); h = diff(x)
    rhs = [6 * ((y[i+1] - y[i]) / h[i] - (y[i] - y[i-1]) / h[i-1]) for i in 2:n-1]
    A = SymTridiagonal(2 .* (h[1:end-1] .+ h[2:end]), h[2:end-1])
    M = [0.0; A \ rhs; 0.0]                           # natural spline: M = 0 at both ends
    return CubicSpline(collect(float.(x)), collect(float.(y)), M)
end
function (s::CubicSpline)(t)                          # a callable struct (Module 7)
    i = clamp(searchsortedlast(s.x, t), 1, length(s.x) - 1)
    h = s.x[i+1] - s.x[i]; a = (s.x[i+1] - t) / h; b = (t - s.x[i]) / h
    return a * s.y[i] + b * s.y[i+1] + ((a^3 - a) * s.M[i] + (b^3 - b) * s.M[i+1]) * h^2 / 6
end
for n in (10, 20, 40, 80)
    xs = range(-1, 1; length=n + 1)
    s = CubicSpline(xs, runge.(xs))
    println("spline with ", lpad(n, 2), " intervals: max error ", round(maximum(abs(s(t) - runge(t)) for t in range(-1, 1; length=2001)); sigdigits=3))
end
```

The spline error falls as h⁴ in the interior once the grid resolves the function (the natural end conditions cost some accuracy at the edges), and nothing blows up.

:::quiz multi
Which statements are true? (Select all that apply.)
- [x] the central difference is more accurate than the forward difference for the same h, as long as rounding doesn't dominate
- [ ] making h smaller always makes a finite-difference derivative more accurate
- [x] the complex-step derivative avoids subtractive cancellation, so it can use a tiny h
- [x] polynomial interpolation at equally spaced points can diverge as the degree grows, even for a smooth function
- [ ] cubic splines need the data at Chebyshev points to be accurate
> Truncation error is O(h) for the forward and O(h²) for the central difference; below the optimal h, rounding error ε/h dominates and grows. The complex step takes no difference of nearby values. Runge's phenomenon is real for analytic functions like 1/(1+25x²). Splines are local, low-degree pieces and work well on uniform grids.
:::

## 20.4 Quadrature

The composite **trapezoid** rule has error O(h²), **Simpson's** rule O(h⁴). Halving h and combining the two estimates to cancel the leading error term is **Richardson extrapolation**: (4T(h/2) − T(h))/3 is exactly Simpson's rule.

```julia
function trapezoid(f, a, b, n)
    h = (b - a) / n
    s = (f(a) + f(b)) / 2
    for i in 1:n-1
        s += f(a + i * h)
    end
    return s * h
end
function simpson(f, a, b, n)                 # n must be even
    h = (b - a) / n
    s = f(a) + f(b)
    for i in 1:n-1
        s += (isodd(i) ? 4 : 2) * f(a + i * h)
    end
    return s * h / 3
end
f(x) = exp(x) * cos(x)
exact = (exp(π / 2) - 1) / 2                 # ∫₀^{π/2} eˣ cos x dx
println("   n    trapezoid error   ratio     Simpson error    ratio")
let pt = NaN, ps = NaN
    for n in (8, 16, 32, 64, 128)
        et = abs(trapezoid(f, 0, π / 2, n) - exact)
        es = abs(simpson(f, 0, π / 2, n) - exact)
        println(lpad(n, 4), "    ", rpad(round(et; sigdigits=3), 14), rpad(round(pt / et; digits=1), 10),
                rpad(round(es; sigdigits=3), 17), round(ps / es; digits=1))
        pt, ps = et, es
    end
end
```

Each doubling of n divides the trapezoid error by 4 and Simpson's by 16, confirming orders 2 and 4. Measuring these ratios is how you test a quadrature code.

Two refinements make quadrature practical:

**Adaptive integration** refines only where the integrand needs it. Adaptive Simpson compares the Simpson estimate on [a, b] with the sum over its two halves; if they agree within the tolerance, it accepts (with a Richardson correction), otherwise it recurses on each half with half the tolerance.

```julia
function simpson(f, a, b, n)                 # from the previous example
    h = (b - a) / n
    return h / 3 * (f(a) + f(b) + sum((isodd(i) ? 4 : 2) * f(a + i * h) for i in 1:n-1))
end
function adaptive_simpson(f, a, b; tol=1e-10)
    m = (a + b) / 2
    fa, fm, fb = f(a), f(m), f(b)
    whole = (b - a) / 6 * (fa + 4fm + fb)
    evals = Ref(3)
    function rec(a, m, b, fa, fm, fb, whole, tol, depth)
        lm, rm = (a + m) / 2, (m + b) / 2
        flm, frm = f(lm), f(rm); evals[] += 2
        left = (m - a) / 6 * (fa + 4flm + fm)
        right = (b - m) / 6 * (fm + 4frm + fb)
        if depth > 50 || abs(left + right - whole) <= 15tol
            return left + right + (left + right - whole) / 15        # Richardson correction
        end
        return rec(a, lm, m, fa, flm, fm, left, tol / 2, depth + 1) +
               rec(m, rm, b, fm, frm, fb, right, tol / 2, depth + 1)
    end
    return rec(a, m, b, fa, fm, fb, whole, tol, 0), evals[]
end
g(x) = sqrt(x)                     # derivative singular at 0: uniform rules converge slowly
val, n = adaptive_simpson(g, 0.0, 1.0)
println("∫₀¹ √x dx ≈ ", val, "   error ", abs(val - 2 / 3), " with ", n, " evaluations")
println("uniform Simpson with 2000 intervals: error ", abs(simpson(g, 0.0, 1.0, 2000) - 2 / 3))
```

The adaptive rule concentrates its points near x = 0, where √x is badly behaved, and reaches a much smaller error with far fewer evaluations.

**Gaussian quadrature** chooses the nodes as well as the weights, so that n points integrate polynomials of degree 2n − 1 exactly. For smooth integrands it converges exponentially. The Gauss–Legendre nodes are the eigenvalues of a symmetric tridiagonal matrix (the **Golub–Welsch** algorithm), and the weights come from the first components of its eigenvectors — Module 19 in action:

```julia
using LinearAlgebra
function gauss_legendre(n)
    β = [k / sqrt(4k^2 - 1) for k in 1:n-1]           # recurrence coefficients of Legendre polynomials
    E = eigen(SymTridiagonal(zeros(n), β))
    return E.values, 2 .* E.vectors[1, :] .^ 2         # nodes on [-1, 1] and weights
end
function gauss_integrate(f, a, b, n)
    x, w = gauss_legendre(n)
    c, r = (a + b) / 2, (b - a) / 2
    return r * sum(w[i] * f(c + r * x[i]) for i in 1:n)
end
x, w = gauss_legendre(3)
println("3-point nodes: ", round.(x; digits=6), "   weights: ", round.(w; digits=6), "   sum: ", sum(w))
f(x) = exp(x) * cos(x)
exact = (exp(π / 2) - 1) / 2
for n in (2, 4, 6, 8, 10)
    println("Gauss with ", lpad(n, 2), " points: error ", abs(gauss_integrate(f, 0, π / 2, n) - exact))
end
```

Ten Gauss points reach machine precision on this integral, where Simpson's rule with 128 intervals (129 points) was still at 10⁻¹⁰. This is why production integrators such as QuadGK.jl use adaptive Gauss–Kronrod rules.

## Exercises

:::exercise Safeguarded Newton
Write `safe_newton(f, df, a, b; tol=1e-12)` that finds a root in a bracket [a, b] (where `f(a)` and `f(b)` differ in sign) by combining Newton's speed with bisection's safety. Keep the bracket throughout. From the current point x, take the Newton step; if it lands outside the bracket (or `df(x)` is zero), take the bisection midpoint instead. After evaluating f at the new point, shrink the bracket to the half that still contains the sign change. Stop when the step is smaller than `tol` (relative to `max(1, |x|)`) or `f(x) == 0`. Return `(root, iterations)`.

```julia starter
function safe_newton(f, df, a, b; tol=1e-12)
    x = (a + b) / 2
    for k in 1:200
        dx = f(x) / df(x)
        x -= dx
        abs(dx) < tol && return x, k
    end
    return x, 200
end
```

```julia solution
function safe_newton(f, df, a, b; tol=1e-12)
    fa, fb = f(a), f(b)
    sign(fa) == sign(fb) && throw(ArgumentError("root not bracketed"))
    a > b && ((a, fa, b, fb) = (b, fb, a, fa))
    x = (a + b) / 2
    for k in 1:200
        fx = f(x)
        fx == 0 && return x, k
        if sign(fx) == sign(fa)               # keep the half with the sign change
            a, fa = x, fx
        else
            b, fb = x, fx
        end
        d = df(x)
        xn = iszero(d) ? (a + b) / 2 : x - fx / d
        a <= xn <= b || (xn = (a + b) / 2)    # Newton left the bracket: bisect instead
        abs(xn - x) < tol * max(1, abs(x)) && return xn, k
        x = xn
    end
    return x, 200
end
```

```julia tests
r, k = safe_newton(x -> x^3 - 2x - 5, x -> 3x^2 - 2, 2.0, 3.0)
@check_close r 2.0945514815423265 tol=1e-12
@check k <= 10
r2, _ = safe_newton(atan, x -> 1 / (1 + x^2), -2.0, 10.0)      # plain Newton from x = 4 diverges
@check abs(r2) < 1e-12
r3, _ = safe_newton(x -> cos(x) - x, x -> -sin(x) - 1, 1.0, 0.0)  # reversed bracket
@check_close r3 0.7390851332151607 tol=1e-12
r4, _ = safe_newton(x -> x^2 - 2, x -> 2x, 0.0, 2.0)             # starts where f' is fine, still bracketed
@check_close r4 sqrt(2) tol=1e-12
@check_throws ArgumentError safe_newton(x -> x^2 + 1, x -> 2x, 0.0, 1.0)
check_done()
```

**Line by line.** After checking the bracket and ordering it so that a < b, each iteration evaluates f at the current point and first shrinks the bracket to the half where the sign changes (doing this *before* proposing the next point matters: otherwise the midpoint fallback can propose the current point again and stop at once). Then it proposes a Newton step and replaces it with the midpoint if it leaves [a, b] or if f′ = 0. The test must include the endpoints: once x is the root to the last bit, it *is* an endpoint, the Newton correction rounds to x itself, and a strict `a < xn < b` would throw away the converged value in favour of a bisection step. Because the bracket always contains a root, so the method can never diverge; near the root the Newton steps stay inside and convergence is quadratic. For `atan`, plain Newton diverges from |x| > 1.39 (each step overshoots further), but the bracket forces bisection until the iterate is close enough. This combination, refined with inverse quadratic interpolation, is Brent's method, the default root finder in most libraries.
:::

:::exercise Romberg integration
Write `romberg(f, a, b; levels=8)` that builds the Romberg table: R[i, 1] is the trapezoid rule with 2^(i−1) intervals (reusing the previous level's sum and adding only the new midpoints), and R[i, j] = R[i, j−1] + (R[i, j−1] − R[i−1, j−1])/(4^(j−1) − 1). Return the most extrapolated value `R[levels, levels]`. Each column cancels one more even power of h from the error.

```julia starter
function romberg(f, a, b; levels=8)
    n = 2^(levels - 1)
    h = (b - a) / n
    return h * ((f(a) + f(b)) / 2 + sum(f(a + i * h) for i in 1:n-1))
end
```

```julia solution
function romberg(f, a, b; levels=8)
    R = zeros(levels, levels)
    h = b - a
    R[1, 1] = h * (f(a) + f(b)) / 2
    for i in 2:levels
        h /= 2
        mids = sum(f(a + (2k - 1) * h) for k in 1:2^(i-2))     # only the new points
        R[i, 1] = R[i-1, 1] / 2 + h * mids
        for j in 2:i                                              # Richardson extrapolation
            R[i, j] = R[i, j-1] + (R[i, j-1] - R[i-1, j-1]) / (4^(j-1) - 1)
        end
    end
    return R[levels, levels]
end
```

```julia tests
@check_close romberg(x -> exp(x) * cos(x), 0, π / 2) (exp(π / 2) - 1) / 2 tol=1e-13
@check_close romberg(x -> x^5 - 3x^2, 0, 2; levels=4) 64 / 6 - 8 tol=1e-12
@check_close romberg(x -> 1 / (1 + x^2), 0, 1; levels=10) π / 4 tol=1e-14
@check_close romberg(sin, 0, π; levels=2) 2π / 3 tol=1e-12          # = Simpson's rule with two intervals
calls = Ref(0)
romberg(x -> (calls[] += 1; x^2), 0, 1; levels=6)
@check calls[] == 2^5 + 1
check_done()
```

**Line by line.** Halving h adds the midpoints of the previous intervals only, so all the function values are reused and the total number of evaluations is 2^(levels−1) + 1, which the last test checks by counting calls. The first column has error c₁h² + c₂h⁴ + …; combining two neighbouring entries with weights 4/3 and −1/3 cancels the h² term (giving Simpson's rule), the next column cancels h⁴, and so on. For smooth integrands the diagonal converges very fast. The starter returns only the plain trapezoid value R[levels, 1], which is accurate to O(h²).
:::

## Challenge questions

**1.** Your Newton iteration for a system of equations converges, but each step reduces the error only by a factor of about 10 instead of squaring it. What are the likely causes?

:::answer Answer
Quadratic convergence needs the exact Jacobian and a simple root. Linear convergence suggests (1) the Jacobian is wrong or approximated (a bug in one entry, a finite-difference Jacobian with a poor step, or a Jacobian frozen from an earlier iterate); (2) the root is singular (the Jacobian at the root is singular, the multi-dimensional analogue of a double root); or (3) a damping factor or line search is still shortening the steps near the root. Checking the Jacobian against finite differences or a complex-step derivative is the first test.
:::

**2.** A colleague differentiates measured data (noise level 10⁻³, spacing 10⁻⁴) with a central difference and gets garbage. Explain, and suggest a fix.

:::answer Answer
The rounding error analysis applies with ε replaced by the noise level δ = 10⁻³: the noise contributes about δ/h = 10 to the derivative, far larger than the signal. Differentiation amplifies noise. Fixes: use a larger effective h (difference over points farther apart), smooth first or fit a local polynomial (Savitzky–Golay filter), fit a smoothing spline and differentiate it, or, best, avoid differentiating the data by reformulating (for instance integrate the model instead).
:::

**3.** Why does the trapezoid rule converge *exponentially* fast for a smooth periodic function integrated over a full period, although its usual error is O(h²)?

:::answer Answer
The Euler–Maclaurin formula expresses the trapezoid error as a series in h², whose coefficients involve the differences of odd derivatives at the two endpoints, f^(2k−1)(b) − f^(2k−1)(a). For a smooth function integrated over a whole period, every one of these differences is zero, so no power of h survives and the error decays faster than any power — exponentially for analytic functions. This is why the trapezoid rule (equivalently the discrete Fourier transform) is the method of choice for periodic integrals.
:::

## Module project: the large-amplitude pendulum

**Goal.** A pendulum of length ℓ released from rest at angle θ₀ has period T(θ₀) = (4/ω₀)·K(sin(θ₀/2)), where ω₀ = √(g/ℓ) and K is the complete elliptic integral of the first kind,

K(k) = ∫₀^{π/2} dφ / √(1 − k² sin² φ).

For small angles K → π/2 and T → 2π/ω₀. Write the integral yourself and:

1. compute K(k) three ways — Simpson's rule, Gauss–Legendre, and the arithmetic–geometric mean formula K(k) = π / (2·agm(1, √(1 − k²))) — and compare their accuracy and cost;
2. tabulate T/T₀ for amplitudes from 10° to 179°, and compare with the series 1 + θ₀²/16 + 11θ₀⁴/3072;
3. find the amplitude at which the period is exactly 10 % longer than the small-angle value, using your safeguarded root finder with the derivative from the complex step;
4. explain why every method struggles as θ₀ → 180°.

:::answer Full solution with line-by-line explanation
```julia
using LinearAlgebra
fix(x, d) = round(x; digits=d)          # fixed decimals, for printing
sig(x, d) = round(x; sigdigits=d)       # significant digits

# ---- quadrature rules from this module ----
function simpson(f, a, b, n)
    h = (b - a) / n
    s = f(a) + f(b)
    for i in 1:n-1
        s += (isodd(i) ? 4 : 2) * f(a + i * h)
    end
    return s * h / 3
end
function gauss_legendre(n)
    β = [k / sqrt(4k^2 - 1) for k in 1:n-1]
    E = eigen(SymTridiagonal(zeros(n), β))
    return E.values, 2 .* E.vectors[1, :] .^ 2
end
const GL20 = gauss_legendre(20)              # computed once, reused
function gauss(f, a, b, (x, w)=GL20)
    c, r = (a + b) / 2, (b - a) / 2
    return r * sum(w[i] * f(c + r * x[i]) for i in eachindex(x))
end

# ---- three ways to compute K(k) ----
K_simpson(k; n=64) = simpson(φ -> 1 / sqrt(1 - k^2 * sin(φ)^2), 0, π / 2, n)
K_gauss(k) = gauss(φ -> 1 / sqrt(1 - k^2 * sin(φ)^2), 0, π / 2)
function agm(a, b)
    while abs(a - b) > 4eps(real(float(typeof(a)))) * abs(a)
        a, b = (a + b) / 2, sqrt(a * b)
    end
    return (a + b) / 2
end
K_agm(k) = π / (2 * agm(one(k), sqrt(1 - k^2)))

println("K(k) by three methods (reference: AGM)")
println("    θ₀     K (AGM)               Simpson err   Gauss err")
for θdeg in (10, 60, 120, 170, 179)
    k = sin(deg2rad(θdeg) / 2)
    ref = K_agm(k)
    println(lpad(θdeg, 6), "°   ", rpad(fix(ref, 15), 20), "  ", rpad(sig(abs(K_simpson(k) - ref), 3), 12), "  ", sig(abs(K_gauss(k) - ref), 3))
end

# ---- period ratio T/T₀ = (2/π) K(sin(θ₀/2)) ----
ratio(θ) = 2 / π * K_agm(sin(θ / 2))
series(θ) = 1 + θ^2 / 16 + 11θ^4 / 3072
println("\nperiod relative to the small-angle value")
println("    θ₀     T/T₀        series      series err")
for θdeg in (10, 30, 60, 90, 120, 150, 179)
    θ = deg2rad(θdeg)
    println(lpad(θdeg, 6), "°   ", rpad(fix(ratio(θ), 6), 10), "  ", rpad(fix(series(θ), 6), 10), "  ", sig(abs(series(θ) - ratio(θ)), 3))
end

# ---- the amplitude with a 10 % longer period ----
function safe_newton(f, df, a, b; tol=1e-13)
    fa = f(a)
    x = (a + b) / 2
    for k in 1:200
        fx = f(x)
        fx == 0 && return x, k
        if sign(fx) == sign(fa)
            a, fa = x, fx
        else
            b = x
        end
        d = df(x)
        xn = iszero(d) ? (a + b) / 2 : x - fx / d
        a <= xn <= b || (xn = (a + b) / 2)
        abs(xn - x) < tol * max(1, abs(x)) && return xn, k
        x = xn
    end
    return x, 200
end
g(θ) = ratio(θ) - 1.1
dg(θ) = imag(g(θ + im * 1e-20)) / 1e-20         # complex-step derivative of the whole chain
θstar, its = safe_newton(g, dg, 0.1, 3.0)
println("\nT = 1.1 T₀ at θ₀ = ", fix(θstar, 10), " rad = ", fix(rad2deg(θstar), 6), "°  (", its,
        " iterations, check: ", ratio(θstar), ")")
println("complex-step derivative there: ", fix(dg(θstar), 12), ", central difference: ",
        fix((g(θstar + 1e-5) - g(θstar - 1e-5)) / 2e-5, 12))

# ---- why θ₀ → 180° is hard ----
println("\nnear the top: K(k) ~ ln(4/k′) with k′ = cos(θ₀/2)")
for θdeg in (179.0, 179.9, 179.99)
    θ = deg2rad(θdeg); k = sin(θ / 2); kp = cos(θ / 2)
    println("θ₀ = ", rpad(θdeg, 6), "°  K = ", rpad(fix(K_agm(k), 8), 11), "  ln(4/k′) = ", rpad(fix(log(4 / kp), 8), 11),
            "  Gauss error ", sig(abs(K_gauss(k) - K_agm(k)), 2))
end
```

**Results.** For moderate amplitudes all three methods agree to near machine precision: Simpson with 64 intervals and Gauss with 20 points both reach about 10⁻¹⁵ from 10° to 120°. That is far better than Simpson's O(h⁴) would suggest, because the integrand is smooth and even about both endpoints, so the trapezoid-like error terms cancel (challenge question 3). As θ₀ grows the integrand develops a sharp peak at φ = π/2: at 170° both rules are down to about 6 digits and at 179° to 1–2, while the AGM stays exact. The period at 90° is 18 % longer than the small-angle value, at 179° almost 3.9 times longer. The quartic series is good to 3·10⁻⁴ at 60° and useless near 180°. A period 10 % longer occurs at θ₀ ≈ 1.210 rad ≈ 69.3°, found in 6 iterations, and the complex-step derivative agrees with a central difference to about 10 digits.

**Line by line.**

- `GL20 = gauss_legendre(20)` computes the nodes and weights once; recomputing an eigen-decomposition for every integral would dominate the cost. `const` keeps the global type-stable (Module 15).
- `agm` iterates the arithmetic and geometric means, which converge quadratically to a common limit. The stopping test uses the machine epsilon of the working *type*, `eps(Float64)` for ordinary numbers, scaled by |a|; it also works for `BigFloat` and for complex arguments (`real(float(typeof(a)))` turns `ComplexF64` into `Float64`). Writing `eps(a)` would be a bug: that is the spacing of floats *at* a, and 4·eps(a)·|a| can be smaller than the last-bit difference the iteration settles into, so the loop would never stop. This is why `K_agm` accepts a complex `k` later.
- `ratio(θ)` is T/T₀ = (2/π)K: the factor 4/ω₀ over 2π/ω₀.
- `dg` differentiates the whole chain `ratio` → `K_agm` → `agm` → `sqrt` with the complex step: the complex number flows through `sin`, `sqrt` and the AGM loop unchanged, because all of them are generic. The step h = 10⁻²⁰ is far below what a finite difference could use, since nothing is subtracted.
- `safe_newton` is a compact version of the exercise. It updates the bracket from f(x) first and then proposes the next point, so it never leaves an interval known to contain the root.
- Near θ₀ = 180° the integrand 1/√(1 − k² sin²φ) has an almost-singularity at φ = π/2, where 1 − k² = k′² → 0. Fixed rules can't resolve a peak of width k′, so their errors grow; K itself diverges logarithmically, K ≈ ln(4/k′), which the last table confirms. The AGM formula is immune because it never samples the integrand. Physically, a pendulum released almost upside down hesitates near the top for a long time, so its period grows without bound as θ₀ → 180°.
:::
