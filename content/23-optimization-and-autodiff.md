---
title: Optimization and Automatic Differentiation
part: Part IV · Scientific Computing
focus: ★★★ Essential
time: 9 h
summary: Minimising functions — golden-section search in one dimension; gradient descent and why ill-conditioning slows it; backtracking (Armijo) line search; Newton's method and the BFGS quasi-Newton method; nonlinear least squares with Gauss–Newton and Levenberg–Marquardt. Derivatives without pain — forward-mode automatic differentiation built from scratch with dual numbers and multiple dispatch, gradients and Jacobians, and a small reverse-mode (backpropagation) engine; when to use which; what Optim.jl, ForwardDiff.jl, Zygote/Enzyme and JuMP provide. Project: fitting a damped oscillation to noisy data with Levenberg–Marquardt, using Jacobians from your own dual numbers, with parameter uncertainties.
---

Optimization — finding the x that minimises f(x) — underlies fitting, machine learning, design and much of physics (ground states, variational principles, least action). Nearly every good optimiser uses **derivatives**, and getting derivatives right and cheaply is where Julia shines: its generic code and multiple dispatch make **automatic differentiation** (AD) almost effortless. In this module you'll build both.

## 23.1 One dimension: golden-section search

For a unimodal function on [a, b] (one minimum, no derivatives needed), **golden-section search** shrinks the bracket by the factor 1/φ ≈ 0.618 per function evaluation, by placing the two interior points so that one of them can be reused in the next step:

```julia
function golden(f, a, b; tol=1e-10)
    r = (sqrt(5) - 1) / 2                  # 1/φ
    c, d = b - r * (b - a), a + r * (b - a)
    fc, fd = f(c), f(d)
    evals = 2
    while b - a > tol
        if fc < fd                          # the minimum is in [a, d]
            b, d, fd = d, c, fc
            c = b - r * (b - a); fc = f(c)
        else                                # the minimum is in [c, b]
            a, c, fc = c, d, fd
            d = a + r * (b - a); fd = f(d)
        end
        evals += 1
    end
    return (a + b) / 2, evals
end
xmin, n = golden(x -> (x - 1.3)^2 + sin(3x), 0.0, 2.0)
println("minimum at x = ", xmin, " after ", n, " evaluations")
```

Like bisection for roots, it is slow but certain. Brent's method combines it with parabolic interpolation for speed (`Optim.optimize(f, a, b)` uses it).

## 23.2 Gradient descent and its weakness

In many dimensions, the negative gradient −∇f points downhill. **Gradient descent** steps xₖ₊₁ = xₖ − α∇f(xₖ). The step length α must be chosen; a robust rule is **backtracking line search**: start with α = 1 and halve it until the **Armijo condition** f(x − α∇f) ≤ f(x) − c·α‖∇f‖² (sufficient decrease, with c ≈ 10⁻⁴) holds.

Gradient descent's weakness is **ill-conditioning**. On a long, narrow valley the gradient points mostly across the valley, not along it, so the iterates zig-zag. The number of iterations grows in proportion to the condition number κ of the Hessian (the ratio of largest to smallest curvature):

```julia
using LinearAlgebra
function gradient_descent(f, ∇f, x; tol=1e-8, maxiter=100_000)
    for k in 1:maxiter
        g = ∇f(x)
        norm(g) < tol && return x, k
        α, fx = 1.0, f(x)
        while f(x - α * g) > fx - 1e-4 * α * dot(g, g)     # Armijo backtracking
            α /= 2
        end
        x = x - α * g
    end
    return x, maxiter
end
for κ in (1, 10, 100, 1000)
    f(x) = (x[1]^2 + κ * x[2]^2) / 2              # Hessian diag(1, κ): condition number κ
    ∇f(x) = [x[1], κ * x[2]]
    x, k = gradient_descent(f, ∇f, [1.0, 1.0])
    println("κ = ", lpad(κ, 4), ": ", lpad(k, 5), " iterations")
end
```

The iteration count grows roughly in proportion to κ. Real problems (fits with parameters of very different scales, neural networks) are often badly conditioned, which is why rescaling variables helps, and why methods that use curvature information are worth their cost.

## 23.3 Newton and quasi-Newton methods

**Newton's method** minimises the local quadratic model: it solves H·p = −∇f with the Hessian H and steps x ← x + p. Near a minimum it converges quadratically and is unaffected by conditioning (on a quadratic it converges in one step). But computing and factoring the n×n Hessian costs O(n³) per step, and far from the minimum H may not be positive definite, so practical codes add a line search or a trust region.

**BFGS**, the workhorse of smooth unconstrained optimization, builds an approximation to the *inverse* Hessian from the gradients it has already seen: after a step s = xₖ₊₁ − xₖ with gradient change y = ∇fₖ₊₁ − ∇fₖ, it updates

H ← (I − ρsyᵀ) H (I − ρysᵀ) + ρssᵀ,  ρ = 1/(yᵀs)

so that the new H maps y to s, as the true inverse Hessian approximately would. No second derivatives are ever computed, and convergence is superlinear.

```julia
using LinearAlgebra
function gradient_descent(f, ∇f, x; tol=1e-8, maxiter=100_000)     # from 23.2
    for k in 1:maxiter
        g = ∇f(x)
        norm(g) < tol && return x, k
        α, fx = 1.0, f(x)
        while f(x - α * g) > fx - 1e-4 * α * dot(g, g)
            α /= 2
        end
        x = x - α * g
    end
    return x, maxiter
end
function bfgs(f, ∇f, x; tol=1e-10, maxiter=1000)
    n = length(x)
    H = Matrix{Float64}(I, n, n)            # initial inverse-Hessian guess
    g = ∇f(x)
    for k in 1:maxiter
        norm(g) < tol && return x, k
        p = -H * g                          # quasi-Newton direction
        α, fx = 1.0, f(x)
        while f(x + α * p) > fx + 1e-4 * α * dot(g, p)
            α /= 2
        end
        s = α * p
        xnew = x + s
        gnew = ∇f(xnew)
        y = gnew - g
        if dot(y, s) > 1e-12                # skip the update if curvature is not positive
            ρ = 1 / dot(y, s)
            H = (I - ρ * s * y') * H * (I - ρ * y * s') + ρ * s * s'
        end
        x, g = xnew, gnew
    end
    return x, maxiter
end
rosen(x) = (1 - x[1])^2 + 100 * (x[2] - x[1]^2)^2          # the Rosenbrock "banana" valley
∇rosen(x) = [-2(1 - x[1]) - 400x[1] * (x[2] - x[1]^2), 200(x[2] - x[1]^2)]
xb, kb = bfgs(rosen, ∇rosen, [-1.2, 1.0])
xg, kg = gradient_descent(rosen, ∇rosen, [-1.2, 1.0]; tol=1e-6)
println("BFGS:             ", round.(xb; digits=8), " in ", kb, " iterations")
println("gradient descent: ", round.(xg; digits=6), " in ", kg, " iterations (looser tolerance)")
```

On Rosenbrock's curved valley BFGS needs a few dozen iterations; gradient descent needs thousands, even with a looser tolerance. For very large problems (millions of variables) where an n×n matrix doesn't fit, **L-BFGS** keeps only the last few (s, y) pairs.

:::quiz single
Gradient descent takes 50 000 iterations to fit a model whose two parameters are a length in metres (≈ 10⁻⁹) and a rate in s⁻¹ (≈ 10⁶). What is the most effective first fix?
- [ ] use a smaller fixed step size
- [x] rescale the parameters so that both are of order one
- [ ] switch to Float32 to make each iteration faster
- [ ] run gradient descent with more iterations
> Wildly different parameter scales make the Hessian extremely ill-conditioned (curvatures differ by many orders of magnitude), and gradient descent's iteration count grows with the condition number. Rescaling (fitting x/10⁻⁹ and k/10⁶) often fixes it outright; a quasi-Newton method would also cope much better.
:::

## 23.4 Automatic differentiation: forward mode

Every optimiser above needs ∇f. Writing gradients by hand is error-prone (the Rosenbrock gradient above is a typical source of bugs); finite differences are inaccurate (Module 20). **Automatic differentiation** computes exact derivatives (to rounding) by applying the chain rule to every elementary operation as the program runs.

**Forward mode** uses **dual numbers** a + bε with ε² = 0. Then f(a + ε) = f(a) + f′(a)ε for any differentiable f built from operations that know this rule: the derivative rides along with the value. In Julia, a dual number is a small struct, and teaching it the rules is just adding methods (Module 9):

```julia
struct Dual <: Number
    v::Float64          # value
    d::Float64          # derivative
end
import Base: +, -, *, /, ^, sin, cos, exp, log, sqrt, abs, convert, promote_rule
+(a::Dual, b::Dual) = Dual(a.v + b.v, a.d + b.d)
-(a::Dual, b::Dual) = Dual(a.v - b.v, a.d - b.d)
-(a::Dual) = Dual(-a.v, -a.d)
*(a::Dual, b::Dual) = Dual(a.v * b.v, a.d * b.v + a.v * b.d)             # product rule
/(a::Dual, b::Dual) = Dual(a.v / b.v, (a.d * b.v - a.v * b.d) / b.v^2)   # quotient rule
^(a::Dual, n::Integer) = Dual(a.v^n, n * a.v^(n - 1) * a.d)
sin(a::Dual) = Dual(sin(a.v), cos(a.v) * a.d)                           # chain rule, one function at a time
cos(a::Dual) = Dual(cos(a.v), -sin(a.v) * a.d)
exp(a::Dual) = Dual(exp(a.v), exp(a.v) * a.d)
log(a::Dual) = Dual(log(a.v), a.d / a.v)
sqrt(a::Dual) = Dual(sqrt(a.v), a.d / (2sqrt(a.v)))
convert(::Type{Dual}, x::Real) = Dual(x, 0.0)                           # constants have zero derivative
promote_rule(::Type{Dual}, ::Type{<:Real}) = Dual                       # so 2 * x and x + 1 work
derivative(f, x) = f(Dual(x, 1.0)).d

f(x) = exp(sin(x)) / sqrt(1 + x^2) + 3x * log(x)
x0 = 1.7
fp_exact(x) = exp(sin(x)) * cos(x) / sqrt(1 + x^2) - exp(sin(x)) * x / (1 + x^2)^1.5 + 3log(x) + 3
println("dual numbers: ", derivative(f, x0))
println("by hand:      ", fp_exact(x0))
println("central diff: ", (f(x0 + 1e-6) - f(x0 - 1e-6)) / 2e-6)
```

The function `f` was written with no thought of derivatives, yet calling it with a `Dual` computes f′ exactly, because each operation dispatches to the method with its derivative rule, and `promote_rule` makes mixed expressions like `3x` and `1 + x^2` convert the constants to duals with zero derivative. This is exactly how **ForwardDiff.jl** works (with more care: tags against perturbation confusion, many partials at once, and rules for all of Base).

For a function of n variables, forward mode gives one directional derivative per pass. The gradient needs n passes, one per unit vector (ForwardDiff does several at once by carrying a tuple of partials). So forward mode is ideal when there are few inputs: derivatives of scalar functions, Jacobians of small systems, sensitivities with respect to a few parameters.

## 23.5 Reverse mode: backpropagation

For a scalar function of **many** inputs, such as a loss function of a million neural-network weights, **reverse mode** computes the entire gradient in one forward and one backward pass, at a cost of a small multiple of evaluating f. It records the computation as a graph during the forward pass, then propagates ∂f/∂(node) backwards from the output with the chain rule. Here is a minimal engine:

```julia
mutable struct Node
    val::Float64
    grad::Float64
    parents::Vector{Tuple{Node,Float64}}     # (parent, ∂self/∂parent)
end
Node(v) = Node(v, 0.0, Tuple{Node,Float64}[])
Base.:+(a::Node, b::Node) = Node(a.val + b.val, 0.0, [(a, 1.0), (b, 1.0)])
Base.:*(a::Node, b::Node) = Node(a.val * b.val, 0.0, [(a, b.val), (b, a.val)])
Base.:+(a::Node, c::Real) = Node(a.val + c, 0.0, [(a, 1.0)])
Base.:*(c::Real, a::Node) = Node(c * a.val, 0.0, [(a, Float64(c))])
Base.sin(a::Node) = Node(sin(a.val), 0.0, [(a, cos(a.val))])
Base.exp(a::Node) = (e = exp(a.val); Node(e, 0.0, [(a, e)]))

function backward!(out::Node)
    order = Node[]; seen = Set{Node}()          # topological order by depth-first search
    function visit(n)
        n in seen && return
        push!(seen, n)
        foreach(p -> visit(p[1]), n.parents)
        push!(order, n)
    end
    visit(out)
    out.grad = 1.0
    for n in reverse(order)                     # outputs before inputs
        for (p, local_grad) in n.parents
            p.grad += n.grad * local_grad       # chain rule, accumulated over all paths
        end
    end
end

x, y, z = Node(0.5), Node(-1.2), Node(2.0)
out = exp(x * y) + sin(z) * x + 3 * (y * z)      # f(x, y, z) = e^{xy} + x sin z + 3yz
backward!(out)
println("value ", out.val)
println("∇f by reverse mode: ", (x.grad, y.grad, z.grad))
println("∇f by hand:         ", (-1.2 * exp(-0.6) + sin(2.0), 0.5 * exp(-0.6) + 6.0, 0.5 * cos(2.0) - 3.6))
```

`x.grad` collects the contributions from every path along which x influenced the output (here x appears twice), which is why gradients are *accumulated* with `+=`. Production reverse-mode systems (**Zygote.jl**, **Enzyme.jl**, **Mooncake.jl**, and the engines inside PyTorch and JAX) avoid building a graph of heap objects for every scalar, but the mathematics is the same.

**Which mode?** For f: ℝⁿ → ℝᵐ, forward mode costs about n evaluations of f for the full Jacobian, reverse mode about m. Few inputs and many outputs: forward. Many inputs and one output (losses, energies, log-likelihoods): reverse.

:::quiz multi
Which statements are true? (Select all that apply.)
- [x] forward-mode AD with dual numbers gives derivatives exact to rounding error, with no step size to choose
- [ ] automatic differentiation works by differentiating the source code symbolically, like a computer algebra system
- [x] the gradient of a scalar loss with 10⁶ parameters is much cheaper by reverse mode than by forward mode
- [x] in Julia, a dual-number type works with existing generic code because operations dispatch on the argument types
- [ ] BFGS needs the exact Hessian at every iteration
> AD applies the chain rule to the operations actually executed, numerically, so there is no expression swell and no truncation error. Forward mode needs one pass per input, reverse mode one pass per output. Generic Julia functions accept any `Number` subtype that implements the operations. BFGS builds an approximation of the inverse Hessian from gradient differences.
:::

## 23.6 Nonlinear least squares

Fitting a model m(t; p) to data (tᵢ, yᵢ) means minimising S(p) = Σrᵢ² with residuals rᵢ = m(tᵢ; p) − yᵢ. With the Jacobian J of the residuals:

- **Gauss–Newton** linearises r and solves the linear least-squares problem J·δ ≈ −r (with QR, Module 19) for the step δ. Fast near the solution when the fit is good, but it can diverge from a poor start.
- **Levenberg–Marquardt** solves (JᵀJ + λ·diag(JᵀJ))·δ = −Jᵀr instead: for small λ it is Gauss–Newton, for large λ a short gradient-descent step. λ is decreased after a successful step and increased after a failed one, which makes it robust far from the solution and fast near it.

At the solution, the parameter covariance is approximately σ²(JᵀJ)⁻¹, with σ² estimated from the residuals as S/(N − number of parameters). The square roots of its diagonal are the **parameter error bars**. You'll build all of this in the project.

## 23.7 In practice: the package ecosystem

Display only (these are packages, not part of the standard library):

```julia norun
using Optim, ForwardDiff
rosen(x) = (1 - x[1])^2 + 100 * (x[2] - x[1]^2)^2
res = optimize(rosen, [-1.2, 1.0], BFGS(); autodiff = :forward)   # gradient by ForwardDiff
Optim.minimizer(res)
ForwardDiff.gradient(rosen, [1.0, 2.0])        # exact gradient
ForwardDiff.hessian(rosen, [1.0, 2.0])
using Zygote
Zygote.gradient(x -> sum(abs2, x) / 2, [1.0, 2.0, 3.0])    # reverse mode
using JuMP, Ipopt                              # modelling language for constrained optimization
model = Model(Ipopt.Optimizer)
@variable(model, x >= 0); @variable(model, y >= 0)
@constraint(model, x + 2y <= 4)
@objective(model, Max, x * y)
optimize!(model)
```

Use **Optim.jl** or **NLopt.jl** for unconstrained and bound-constrained problems, **LsqFit.jl** or **NonlinearSolve.jl** for least squares, **JuMP** for constrained, linear, integer and conic programming, **ForwardDiff** for small gradients and Jacobians, and **Enzyme** or **Zygote** for large gradients.

## Exercises

:::exercise Extend the dual numbers
Using the `Dual` type from 23.4 (provided in the starter), write `derivative(f, x)` and add whatever methods are needed so that the tests pass: mixed arithmetic with ordinary numbers in either order (`2x`, `x / 3`, `1 - x`, `1 / x`), real powers `x^1.5`, `tanh`, and comparisons such as `x < 2` (compare the values). Also make `derivative` work for a function that uses `if` on the input.

```julia starter
struct Dual <: Number
    v::Float64
    d::Float64
end
import Base: +, -, *, /, ^, sin, exp, tanh, <, convert, promote_rule
+(a::Dual, b::Dual) = Dual(a.v + b.v, a.d + b.d)
*(a::Dual, b::Dual) = Dual(a.v * b.v, a.d * b.v + a.v * b.d)
sin(a::Dual) = Dual(sin(a.v), cos(a.v) * a.d)
exp(a::Dual) = Dual(exp(a.v), exp(a.v) * a.d)
derivative(f, x) = f(Dual(x, 1.0)).d
```

```julia solution
struct Dual <: Number
    v::Float64
    d::Float64
end
import Base: +, -, *, /, ^, sin, exp, tanh, <, convert, promote_rule
+(a::Dual, b::Dual) = Dual(a.v + b.v, a.d + b.d)
-(a::Dual, b::Dual) = Dual(a.v - b.v, a.d - b.d)
-(a::Dual) = Dual(-a.v, -a.d)
*(a::Dual, b::Dual) = Dual(a.v * b.v, a.d * b.v + a.v * b.d)
/(a::Dual, b::Dual) = Dual(a.v / b.v, (a.d * b.v - a.v * b.d) / b.v^2)
^(a::Dual, p::Real) = Dual(a.v^p, p * a.v^(p - 1) * a.d)
^(a::Dual, n::Integer) = Dual(a.v^n, n * a.v^(n - 1) * a.d)    # also resolves the ambiguity with Base
sin(a::Dual) = Dual(sin(a.v), cos(a.v) * a.d)
exp(a::Dual) = Dual(exp(a.v), exp(a.v) * a.d)
tanh(a::Dual) = (t = tanh(a.v); Dual(t, (1 - t^2) * a.d))
<(a::Dual, b::Dual) = a.v < b.v
<(a::Dual, b::Real) = a.v < b                # comparisons don't promote for non-Real numbers
<(a::Real, b::Dual) = a < b.v
convert(::Type{Dual}, x::Real) = Dual(x, 0.0)
promote_rule(::Type{Dual}, ::Type{<:Real}) = Dual
derivative(f, x) = f(Dual(x, 1.0)).d
```

```julia tests
@check_close derivative(x -> 2x + 1, 3.0) 2.0 tol=1e-14
@check_close derivative(x -> x / 3 - 1 / x, 2.0) 1 / 3 + 1 / 4 tol=1e-14
@check_close derivative(x -> 1 - x * x, 3.0) -6.0 tol=1e-14
@check_close derivative(x -> x^1.5, 4.0) 1.5 * 2.0 tol=1e-14
@check_close derivative(x -> x^3, 2.0) 12.0 tol=1e-14
@check_close derivative(tanh, 0.5) 1 - tanh(0.5)^2 tol=1e-14
@check_close derivative(x -> exp(sin(x)) * x, 1.0) exp(sin(1.0)) * (cos(1.0) * 1.0 + 1) tol=1e-13
relu_ish(x) = x < 2 ? x * x : 4x - 4
@check_close derivative(relu_ish, 1.5) 3.0 tol=1e-14
@check_close derivative(relu_ish, 3.0) 4.0 tol=1e-14
check_done()
```

**Line by line.** Arithmetic between two duals implements the sum, product and quotient rules; unary minus is needed for expressions like `-x`. `convert` turns an ordinary number into a dual with zero derivative, and `promote_rule` tells Julia that `Dual` and any `Real` promote to `Dual`. With those two, Base's fallback methods `*(x::Number, y::Number) = *(promote(x, y)...)` handle `2x`, `x / 3`, `1 - x` and `1 / x` without writing a method for each combination. The power rule for real exponents needs a separate `Integer` method because Base defines `^(x::Number, p::Integer)` specially (for `x^2` literals and to avoid ambiguity). Comparing duals compares their values, so ordinary control flow works: AD follows whichever branch the program actually takes, which is correct away from the switching point. Comparisons are the exception to the promotion story: Base promotes `<` only between `Real`s, and `Dual` is a `Number` but not a `Real`, so `x < 2` needs its own `Dual`–`Real` methods. (ForwardDiff's `Dual` is a subtype of `Real` for this reason.)
:::

:::exercise BFGS with a convergence report
Write `bfgs_min(f, ∇f, x0; tol=1e-8, maxiter=500)` returning a named tuple `(x, f, iterations, converged)`. Use the BFGS inverse-Hessian update from 23.3 with an Armijo backtracking line search on the quasi-Newton direction p = −Hg. If p is not a descent direction (`dot(g, p) >= 0`), reset H to the identity and use p = −g. Skip the update when `dot(y, s) <= 1e-12`. Stop when ‖g‖ < tol.

```julia starter
using LinearAlgebra
function bfgs_min(f, ∇f, x0; tol=1e-8, maxiter=500)
    x = copy(x0)
    for k in 1:maxiter
        g = ∇f(x)
        norm(g) < tol && return (x=x, f=f(x), iterations=k, converged=true)
        x = x - 0.001 * g
    end
    return (x=x, f=f(x), iterations=maxiter, converged=false)
end
```

```julia solution
using LinearAlgebra
function bfgs_min(f, ∇f, x0; tol=1e-8, maxiter=500)
    x = float(copy(x0))
    n = length(x)
    H = Matrix{Float64}(I, n, n)
    g = ∇f(x)
    for k in 0:maxiter
        norm(g) < tol && return (x=x, f=f(x), iterations=k, converged=true)
        k == maxiter && break
        p = -H * g
        if dot(g, p) >= 0                     # not a descent direction: restart
            H = Matrix{Float64}(I, n, n)
            p = -g
        end
        α, fx = 1.0, f(x)
        while f(x + α * p) > fx + 1e-4 * α * dot(g, p) && α > 1e-16
            α /= 2
        end
        s = α * p
        xnew = x + s
        gnew = ∇f(xnew)
        y = gnew - g
        sy = dot(s, y)
        if sy > 1e-12
            ρ = 1 / sy
            Hy = H * y
            H = H - ρ * (s * Hy' + Hy * s') + (ρ^2 * dot(y, Hy) + ρ) * (s * s')   # expanded BFGS update
        end
        x, g = xnew, gnew
    end
    return (x=x, f=f(x), iterations=maxiter, converged=false)
end
```

```julia tests
using LinearAlgebra
rosen(x) = (1 - x[1])^2 + 100 * (x[2] - x[1]^2)^2
∇rosen(x) = [-2(1 - x[1]) - 400x[1] * (x[2] - x[1]^2), 200(x[2] - x[1]^2)]
r = bfgs_min(rosen, ∇rosen, [-1.2, 1.0])
@check r.converged
@check_close r.x [1.0, 1.0] tol=1e-6
@check r.iterations < 100
A = Diagonal([1.0, 10.0, 100.0, 1000.0]); b = [1.0, 2.0, 3.0, 4.0]
q = bfgs_min(x -> dot(x, A * x) / 2 - dot(b, x), x -> A * x - b, zeros(4))
@check_close q.x A \ b tol=1e-7
@check q.iterations <= 30
z = bfgs_min(x -> sum(abs2, x), x -> 2x, [0.0, 0.0])
@check z.iterations == 0 && z.converged
slow = bfgs_min(rosen, ∇rosen, [-1.2, 1.0]; maxiter=3)
@check !slow.converged && slow.iterations == 3
check_done()
```

**Line by line.** The loop runs from iteration 0 so that a starting point which is already optimal reports zero iterations. The direction p = −Hg is a descent direction as long as H is positive definite, which the BFGS update preserves when yᵀs > 0 (guaranteed by a line search satisfying the curvature condition, and checked explicitly here); the reset is a safety net. The expanded form of the update, H − ρ(s(Hy)ᵀ + (Hy)sᵀ) + (ρ²yᵀHy + ρ)ssᵀ, is algebraically equal to (I − ρsyᵀ)H(I − ρysᵀ) + ρssᵀ but uses only matrix–vector products and outer products, O(n²) instead of O(n³). On a convex quadratic with exact line searches BFGS would terminate in n steps; with backtracking it still converges in a few dozen iterations despite a condition number of 1000. The starter is gradient descent with a tiny fixed step, which doesn't converge on Rosenbrock in 500 iterations.
:::

## Challenge questions

**1.** A colleague computes a gradient by forward-mode AD for a loss with 50 000 parameters and finds it 20 000 times slower than evaluating the loss. Is something broken?

:::answer Answer
No: forward mode needs one pass per input direction, so a full gradient costs about n = 50 000 evaluations (less a constant factor if several partials are carried per pass, as ForwardDiff's chunking does). Reverse mode computes the full gradient of a scalar function at a cost of a few function evaluations regardless of n. Use a reverse-mode tool (Enzyme, Zygote, Mooncake) for this problem; keep forward mode for few inputs or for Jacobian–vector products.
:::

**2.** Why does the Levenberg–Marquardt method succeed from starting points where Gauss–Newton diverges, and what does λ → ∞ correspond to?

:::answer Answer
Gauss–Newton trusts the linearised model completely, so far from the solution (or with a nearly singular JᵀJ) it can take huge steps into regions where the linearisation is meaningless, increasing S. Levenberg–Marquardt adds λ·diag(JᵀJ) to JᵀJ, which shortens the step and turns it towards the steepest-descent direction; increasing λ whenever a step fails guarantees that eventually a small enough downhill step is found. As λ → ∞ the step becomes δ ≈ −(1/λ)·diag(JᵀJ)⁻¹·Jᵀr: a tiny, scaled gradient-descent step. As λ → 0 it becomes the Gauss–Newton step with its fast local convergence. It is a trust-region method in disguise.
:::

**3.** Forward-mode AD of `f(x) = x == 0 ? 0.0 : x^2 * sin(1/x)` at x = 0 returns 0. Is that the right derivative? What about `g(x) = sqrt(x^2)` at x = 0?

:::answer Answer
AD differentiates the code path actually executed. For f, at x = 0 the branch returns the constant 0.0, whose derivative is 0, and the true derivative of this function at 0 is indeed 0 (|x² sin(1/x)| ≤ x²), so the answer is right, by luck of the branch. For g = |x|, AD computes sqrt′(0)·(2x·1) = (1/(2·0))·0 = Inf·0 = NaN, while the true derivative doesn't exist (there's a kink). AD is exact where the function is differentiable, but at kinks, branch points and removable singularities it reports whatever the code's local formula gives; libraries define special rules (for `abs`, `max`, `sqrt` at 0) to return a useful subgradient.
:::

## Module project: fitting a damped oscillation

**Goal.** A noisy measurement of a damped oscillator is modelled as

y(t) = A·e^(−γt)·cos(ωt + φ) + c,

with five parameters p = (A, γ, ω, φ, c). Generate synthetic data from known parameters with Gaussian noise, then:

1. implement **Levenberg–Marquardt**, getting the Jacobian of the residuals from **forward-mode dual numbers** (one pass per parameter), not by hand;
2. fit from a rough starting guess, and compare with plain Gauss–Newton from the same start;
3. compute parameter **error bars** from σ²(JᵀJ)⁻¹ and check that the true parameters lie within them;
4. verify the error bars by refitting 100 independent noisy datasets and comparing the spread of the fitted parameters with the predicted errors.

:::answer Full solution with line-by-line explanation
```julia
using LinearAlgebra, Random, Statistics

# ---- forward-mode dual numbers (from 23.4) ----
struct Dual <: Number
    v::Float64
    d::Float64
end
Base.:+(a::Dual, b::Dual) = Dual(a.v + b.v, a.d + b.d)
Base.:-(a::Dual, b::Dual) = Dual(a.v - b.v, a.d - b.d)
Base.:-(a::Dual) = Dual(-a.v, -a.d)
Base.:*(a::Dual, b::Dual) = Dual(a.v * b.v, a.d * b.v + a.v * b.d)
Base.exp(a::Dual) = Dual(exp(a.v), exp(a.v) * a.d)
Base.cos(a::Dual) = Dual(cos(a.v), -sin(a.v) * a.d)
Base.convert(::Type{Dual}, x::Real) = Dual(x, 0.0)
Base.promote_rule(::Type{Dual}, ::Type{<:Real}) = Dual
value(x::Dual) = x.v
value(x::Real) = x

model(t, p) = p[1] * exp(-p[2] * t) * cos(p[3] * t + p[4]) + p[5]
residuals(p, t, y) = [model(t[i], p) - y[i] for i in eachindex(t)]

"Residuals and their Jacobian, one dual-number pass per parameter."
function residuals_and_jacobian(p, t, y)
    n, m = length(t), length(p)
    J = Matrix{Float64}(undef, n, m)
    r = residuals(p, t, y)
    for j in 1:m
        pd = [Dual(p[k], k == j ? 1.0 : 0.0) for k in 1:m]   # seed direction e_j
        rd = residuals(pd, t, y)
        J[:, j] = [x.d for x in rd]
    end
    return r, J
end

function levenberg_marquardt(p, t, y; maxiter=200, tol=1e-10)
    λ = 1e-3
    r, J = residuals_and_jacobian(p, t, y)
    S = sum(abs2, r)
    for k in 1:maxiter
        JTJ = J' * J; g = J' * r
        δ = -(JTJ + λ * Diagonal(diag(JTJ))) \ g
        pnew = p + δ
        rnew = residuals(pnew, t, y)
        Snew = sum(abs2, rnew)
        if Snew < S                                   # success: accept, trust the model more
            converged = (S - Snew) < tol * S && norm(δ) < 1e-8 * (1 + norm(p))
            p, S = pnew, Snew
            r, J = residuals_and_jacobian(p, t, y)
            λ = max(λ / 10, 1e-12)
            converged && return p, S, J, k
        else                                          # failure: shorter, more gradient-like step
            λ *= 10
            λ > 1e12 && return p, S, J, k
        end
    end
    return p, S, J, maxiter
end

function gauss_newton(p, t, y; maxiter=50)
    for k in 1:maxiter
        r, J = residuals_and_jacobian(p, t, y)
        δ = -(J \ r)                                  # linear least squares by QR
        p = p + δ
        (!all(isfinite, p) || norm(p) > 1e6) && return p, k, false
        norm(δ) < 1e-10 * (1 + norm(p)) && return p, k, true
    end
    return p, maxiter, false
end

# ---- synthetic data ----
ptrue = [2.0, 0.3, 4.0, 0.5, 0.2]
σ = 0.05
rng = Xoshiro(42)
t = collect(range(0, 10; length=200))
y = [model(ti, ptrue) for ti in t] .+ σ .* randn(rng, length(t))

p0 = [1.0, 1.0, 3.6, 0.0, 0.0]                        # a rough guess
pfit, S, J, its = levenberg_marquardt(p0, t, y)
dof = length(t) - length(pfit)
s2 = S / dof                                          # estimated noise variance
cov = s2 * inv(J' * J)
err = sqrt.(diag(cov))
names = ("A", "γ", "ω", "φ", "c")
r4(x) = round(x; digits=4)
println("Levenberg–Marquardt converged in ", its, " iterations, residual σ = ", r4(sqrt(s2)), " (true ", σ, ")")
for k in 1:5
    println("  ", names[k], " = ", rpad(r4(pfit[k]), 7), " ± ", rpad(r4(err[k]), 7), "  (true ", ptrue[k], ", ",
            round(abs(pfit[k] - ptrue[k]) / err[k]; digits=1), "σ away)")
end
pg, kg, okg = gauss_newton(p0, t, y)
println("Gauss–Newton from the same start: stopped after ", kg, " iterations at p = ", round.(pg; digits=3),
        ", residual sum ", round(sum(abs2, residuals(pg, t, y)); sigdigits=3), " (LM: ", round(S; sigdigits=3), ")")
pg2, kg2, okg2 = gauss_newton(pfit .+ [0.05, 0.01, 0.02, 0.02, 0.01], t, y)
println("Gauss–Newton started near the solution: converged = ", okg2, " in ", kg2, " iterations")

# ---- check the error bars with 200 independent datasets ----
fits = Matrix{Float64}(undef, 100, 5)
for trial in 1:100
    yt = [model(ti, ptrue) for ti in t] .+ σ .* randn(rng, length(t))
    fits[trial, :] = levenberg_marquardt(p0, t, yt)[1]
end
println("\nparameter  predicted error  observed spread over 100 fits")
for k in 1:5
    println("  ", names[k], "        ", rpad(r4(err[k]), 17), r4(std(fits[:, k])))
end
```

**Results.** Levenberg–Marquardt converges from the rough guess in a few dozen iterations; the estimated noise level matches the true σ = 0.05, and each fitted parameter lies within about two standard errors of the truth, as expected statistically. Gauss–Newton from the same rough start (heavy damping, wrong frequency) takes wild steps and settles at a meaningless point (zero amplitude, negative damping) with a residual far larger than LM's; started near the solution, it converges in a handful of iterations. That is the division of labour Levenberg–Marquardt automates. The predicted error bars agree with the spread of 100 independent fits to within the sampling uncertainty of the spread itself (about 7 %), which validates the covariance formula.

**Line by line.**

- Only the operations used by the model need dual rules: `+`, `-`, `*`, `exp`, `cos`; promotion handles the constants and the data `y` (subtracting a `Float64` from a `Dual`).
- `residuals_and_jacobian` evaluates the residual function with parameter vector `pd`, a `Vector{Dual}` whose j-th entry has derivative 1. The `.d` parts of the result are ∂rᵢ/∂pⱼ for all i at once: column j of the Jacobian. Five passes give the full Jacobian, exactly and with no step size.
- `levenberg_marquardt` damps with λ·diag(JᵀJ) (Marquardt's scaling), which makes the method invariant to rescaling the parameters. λ shrinks by 10 after each success and grows by 10 after each failure. Convergence requires both a negligible decrease in S and a negligible step.
- `gauss_newton` stops when its step becomes tiny, which can also happen at a wrong stationary point, so the residual sum is printed for comparison. It solves J·δ = −r with `\`, a QR-based least-squares solve, avoiding the squared condition number of the normal equations.
- The covariance σ²(JᵀJ)⁻¹ uses the Jacobian at the solution and σ² estimated from the residual sum of squares with N − 5 degrees of freedom. It assumes independent Gaussian noise and a model that is nearly linear in the parameters over the size of the error bars; the 200-dataset experiment checks both assumptions empirically, a habit worth keeping.
:::
