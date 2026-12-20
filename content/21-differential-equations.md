---
title: Differential Equations
part: Part IV · Scientific Computing
focus: ★★★ Essential
time: 10 h
summary: Solving ordinary and partial differential equations from scratch, generically — explicit Euler and Runge–Kutta methods, order of accuracy and how to measure it; adaptive step-size control with an embedded pair; stiffness, stability regions and implicit methods with Newton iterations; symplectic integrators (velocity Verlet) that conserve energy over millions of steps; boundary-value problems by shooting and by finite differences; PDEs by the method of lines — the heat equation with explicit and Crank–Nicolson stepping, stability limits; what DifferentialEquations.jl adds. Project: planetary orbits — RK4, adaptive Dormand–Prince and Verlet compared over a thousand orbits, and the perihelion precession caused by a relativistic correction.
---

An ordinary differential equation (ODE) du/dt = f(u, t) with an initial value u(t₀) = u₀ describes how a state evolves: a pendulum's angle and velocity, the concentrations in a reaction, the positions of planets. Except in textbook cases it must be solved numerically, by stepping forward in time. This module builds the main families of methods, with the questions that decide between them: **how accurate** (the order), **how stable** (stiffness), and **what is conserved** (geometry).

All the code is generic in the state type: the same integrator works for a scalar, a `Vector`, a static tuple or a `BigFloat`, because it only uses `+`, `*` and the user's `f`.

## 21.1 Euler and Runge–Kutta

Euler's method takes the slope at the start of the step: uₙ₊₁ = uₙ + h·f(uₙ, tₙ). Its global error is O(h): halve the step, halve the error. The classical fourth-order **Runge–Kutta** method (RK4) samples the slope four times per step and combines them so that the error is O(h⁴): halve the step, and the error falls 16-fold.

```julia
function euler(f, u0, t0, t1, n)
    h = (t1 - t0) / n
    u, t = u0, t0
    for _ in 1:n
        u = u + h * f(u, t)
        t += h
    end
    return u
end
function rk4(f, u0, t0, t1, n)
    h = (t1 - t0) / n
    u, t = u0, t0
    for _ in 1:n
        k1 = f(u, t)
        k2 = f(u + h / 2 * k1, t + h / 2)
        k3 = f(u + h / 2 * k2, t + h / 2)
        k4 = f(u + h * k3, t + h)
        u = u + h / 6 * (k1 + 2k2 + 2k3 + k4)
        t += h
    end
    return u
end
# test problem: the harmonic oscillator x'' = -x as a first-order system u = (x, v)
osc(u, t) = [u[2], -u[1]]
exact = [cos(2.0), -sin(2.0)]                 # x(0) = 1, v(0) = 0, solution at t = 2
println("    n      Euler error   ratio      RK4 error     ratio")
let pe = NaN, pr = NaN
    for n in (20, 40, 80, 160, 320)
        ee = maximum(abs.(euler(osc, [1.0, 0.0], 0.0, 2.0, n) - exact))
        er = maximum(abs.(rk4(osc, [1.0, 0.0], 0.0, 2.0, n) - exact))
        println(lpad(n, 5), "    ", rpad(round(ee; sigdigits=3), 12), rpad(round(pe / ee; digits=2), 9),
                rpad(round(er; sigdigits=3), 14), round(pr / er; digits=1))
        pe, pr = ee, er
    end
end
```

The ratios confirm the orders: 2 for Euler (first order) and 16 for RK4 (fourth order). With 320 steps RK4 is accurate to about 10⁻¹⁰, while Euler still has an error near 10⁻². Higher order costs more function evaluations per step but saves far more in the number of steps.

The vector version above allocates a new array for every intermediate stage, which is fine for learning and for small systems. For performance (Module 15), represent small states as **tuples** or `NTuple`s, which live in registers, or write an in-place version that updates preallocated buffers.

## 21.2 Adaptive step size

A fixed step wastes work where the solution is smooth and loses accuracy where it changes fast. An **embedded Runge–Kutta pair** computes two estimates of different order from the same stages; their difference estimates the local error, and the step size is adjusted to keep that error near a tolerance:

h_new = h · min(5, max(0.2, 0.9 · (tol/err)^(1/(p+1))))

where p is the lower order. Steps with err > tol are rejected and retried with a smaller h. Here is the Bogacki–Shampine 3(2) pair (the method behind MATLAB's `ode23`):

```julia
function bs23(f, u0, t0, t1; rtol=1e-6, atol=1e-9, h=(t1 - t0) / 100)
    t, u = t0, u0
    k1 = f(u, t)
    ts, us = [t], [u]
    rejected = 0
    while t < t1
        h = min(h, t1 - t)
        k2 = f(u + h / 2 * k1, t + h / 2)
        k3 = f(u + 3h / 4 * k2, t + 3h / 4)
        unew = u + h * (2k1 + 3k2 + 4k3) / 9                      # third order
        k4 = f(unew, t + h)
        err_vec = h * (-5k1 / 72 + k2 / 12 + k3 / 9 - k4 / 8)     # third minus second order
        sc = atol .+ rtol .* max.(abs.(u), abs.(unew))
        err = sqrt(sum(abs2, err_vec ./ sc) / length(sc))        # scaled RMS norm
        if err <= 1
            t, u, k1 = t + h, unew, k4                            # accept (k4 is the next k1: "FSAL")
            push!(ts, t); push!(us, u)
        else
            rejected += 1
        end
        h *= min(5.0, max(0.2, 0.9 * err^(-1 / 3)))
    end
    return ts, us, rejected
end
# a solution with a sharp feature: u' = -50 (u - cos t) relaxes quickly, then follows cos t slowly
ts, us, rej = bs23((u, t) -> [-50 * (u[1] - cos(t))], [0.0], 0.0, 3.0)
hs = diff(ts)
println(length(ts) - 1, " accepted steps, ", rej, " rejected")
println("first steps: ", round.(hs[1:4]; sigdigits=2), "   largest step: ", round(maximum(hs); sigdigits=2))
```

The integrator takes small steps during the fast initial transient and then lengthens them. "FSAL" (first same as last) means the last stage of an accepted step is the first stage of the next, saving one evaluation per step.

## 21.3 Stiffness and implicit methods

Look at the step sizes in the last example: even after the transient has died away, they never exceed about 0.02 although the solution only varies like cos t. The reason is **stiffness**. For the test equation u′ = λu, explicit Euler multiplies u by (1 + hλ) each step, which is stable only if |1 + hλ| ≤ 1, i.e. h ≤ 2/|λ| for real negative λ. Every explicit method has some such limit. With λ = −50, the Bogacki–Shampine method needs h below about 0.05 *for stability*, however smooth the solution is, and its step controller settles somewhat below that limit.

**Implicit** methods evaluate the slope at the *end* of the step. Implicit (backward) Euler, uₙ₊₁ = uₙ + h·f(uₙ₊₁, tₙ₊₁), multiplies u′ = λu by 1/(1 − hλ), which is less than 1 in magnitude for every h > 0 when Re λ < 0: it is **A-stable**. The price is solving an equation for uₙ₊₁ at every step, usually with Newton's method (Module 20) using the Jacobian of f.

```julia
using LinearAlgebra
# A stiff linear system: two decay rates, 1 and 1000
A = [-1.0 0.0; 999.0 -1000.0]          # eigenvalues -1 and -1000
f(u, t) = A * u
u0 = [1.0, 0.0]
exact(t) = [exp(-t), exp(-t) - exp(-1000t)]
function explicit_euler(f, u0, T, n)
    h = T / n; u = u0
    for k in 1:n
        u = u + h * f(u, (k - 1) * h)
    end
    return u
end
function implicit_euler_linear(A, u0, T, n)     # for f = A u, each step solves (I - hA) u_new = u
    h = T / n
    F = lu(I - h * A)                           # factor once: the matrix is the same every step
    u = u0
    for _ in 1:n
        u = F \ u
    end
    return u
end
for n in (100, 400, 1000, 4000)
    h = 2.0 / n
    ee = norm(explicit_euler(f, u0, 2.0, n) - exact(2.0))
    ei = norm(implicit_euler_linear(A, u0, 2.0, n) - exact(2.0))
    println("h = ", rpad(h, 7), " explicit error ", rpad(round(ee; sigdigits=3), 12), " implicit error ", round(ei; sigdigits=3))
end
```

Explicit Euler explodes until h < 2/1000 = 0.002, even though the fast component e^(−1000t) has vanished long before t = 2. Implicit Euler is stable at every step size and accurate at the scale of the slow component. Stiff problems are everywhere in physics: chemical kinetics, circuits, diffusion on fine grids, any system with widely separated time scales. Production stiff solvers (BDF methods, Rosenbrock methods, Radau) are higher-order relatives of implicit Euler.

:::quiz single
A simulation of a chemical reaction network takes 10⁸ steps with RK4, and the solution changes smoothly on a time scale of seconds while the step size stays at 10⁻⁸ s. What is the most likely diagnosis and fix?
- [ ] RK4 isn't accurate enough; switch to an eighth-order explicit method
- [x] the system is stiff (some reaction is very fast); use an implicit (stiff) solver
- [ ] the tolerance is too strict; loosen it to 10⁻²
- [ ] the problem is chaotic, so small steps are unavoidable
> The step size is limited by stability, set by the fastest decay rate, not by the accuracy needed for the smooth solution. Higher-order explicit methods have similar stability limits, and loosening the tolerance doesn't move a stability bound. An implicit method can take steps on the time scale of the solution itself.
:::

## 21.4 Geometric integration: conserving energy

For a Hamiltonian system such as a planet or a molecule, the most important property over long times is often not the local accuracy but whether the integrator respects the **geometry** of the dynamics. RK4 is very accurate per step, yet its energy error grows steadily over time. **Symplectic** integrators preserve the phase-space structure exactly; their energy error stays *bounded* forever.

The **velocity Verlet** method for x″ = a(x) is second order and symplectic:

v_{1/2} = v + (h/2)·a(x);  x_new = x + h·v_{1/2};  v_new = v_{1/2} + (h/2)·a(x_new)

```julia
function verlet(a, x, v, h, n)
    ax = a(x)
    for _ in 1:n
        v += h / 2 * ax
        x += h * v
        ax = a(x)
        v += h / 2 * ax
    end
    return x, v
end
function rk4_osc(x, v, h, n)                 # RK4 on the same system, written for scalars
    for _ in 1:n
        k1x, k1v = v, -sin(x)
        k2x, k2v = v + h / 2 * k1v, -sin(x + h / 2 * k1x)
        k3x, k3v = v + h / 2 * k2v, -sin(x + h / 2 * k2x)
        k4x, k4v = v + h * k3v, -sin(x + h * k3x)
        x += h / 6 * (k1x + 2k2x + 2k3x + k4x)
        v += h / 6 * (k1v + 2k2v + 2k3v + k4v)
    end
    return x, v
end
energy(x, v) = v^2 / 2 - cos(x)              # the pendulum: x'' = -sin x
x0, v0, h = 2.0, 0.0, 0.1
E0 = energy(x0, v0)
println("   t        Verlet |ΔE|     RK4 |ΔE|")
for t in (10, 100, 1000, 10_000)
    n = round(Int, t / h)
    xv, vv = verlet(x -> -sin(x), x0, v0, h, n)
    xr, vr = rk4_osc(x0, v0, h, n)
    println(lpad(t, 6), "    ", rpad(round(abs(energy(xv, vv) - E0); sigdigits=2), 14), round(abs(energy(xr, vr) - E0); sigdigits=2))
end
```

With the same step, RK4 starts more accurate, but its energy drifts linearly in time, whereas Verlet's energy error oscillates within a fixed band no matter how long you integrate. For molecular dynamics, celestial mechanics and particle accelerators, that is decisive. (Verlet also needs only one force evaluation per step, against four for RK4.)

:::quiz multi
Which statements are true? (Select all that apply.)
- [x] halving the step size of a fourth-order method reduces its global error by about 16
- [x] an explicit method applied to a stiff problem is limited by stability, not by accuracy
- [ ] implicit methods are always faster than explicit methods
- [x] a symplectic integrator keeps the energy error of a Hamiltonian system bounded over long times
- [ ] adaptive step control makes a non-stiff solver efficient on stiff problems
> Global error scales as hᵖ. Stiffness forces tiny explicit steps for stability. Implicit methods cost a (non)linear solve per step and pay off only when stiffness limits explicit steps. Symplectic methods conserve a "shadow" energy close to the true one. Adaptive control on a stiff problem merely discovers the stability limit and takes tiny steps anyway.
:::

## 21.5 Boundary-value problems

When conditions are given at two points, such as y(0) = 0 and y(1) = 1, stepping forward from one end doesn't directly apply. Two standard approaches:

- **Shooting:** guess the missing initial slope s, integrate to the far end, and adjust s with a root finder until the far condition is met.
- **Finite differences:** replace derivatives by differences on a grid and solve the resulting (often tridiagonal) linear system, as in Module 19's Schrödinger project.

```julia
using LinearAlgebra
# y'' = -π²/4 · y on [0, 1], y(0) = 0, y(1) = 1: exact solution y = sin(πx/2)
function rk4_end(s; n=200)                       # integrate (y, y') from x = 0 with y'(0) = s
    h = 1 / n; y, p = 0.0, s
    g(y) = -(π^2 / 4) * y
    for _ in 1:n
        k1y, k1p = p, g(y)
        k2y, k2p = p + h / 2 * k1p, g(y + h / 2 * k1y)
        k3y, k3p = p + h / 2 * k2p, g(y + h / 2 * k2y)
        k4y, k4p = p + h * k3p, g(y + h * k3y)
        y += h / 6 * (k1y + 2k2y + 2k3y + k4y)
        p += h / 6 * (k1p + 2k2p + 2k3p + k4p)
    end
    return y
end
# shooting: the miss F(s) = y(1; s) - 1 is linear in s here, so one secant step from two guesses is exact
F(s) = rk4_end(s) - 1
s0, s1 = 0.0, 1.0
s = s1 - F(s1) * (s1 - s0) / (F(s1) - F(s0))
println("shooting: y'(0) = ", s, "   exact π/2 = ", π / 2)
# finite differences: (y[i-1] - 2y[i] + y[i+1]) / h² + (π²/4) y[i] = 0 at the interior points
N = 99; h = 1 / (N + 1)
A = SymTridiagonal(fill(-2 / h^2 + π^2 / 4, N), fill(1 / h^2, N - 1))
rhs = zeros(N); rhs[end] = -1 / h^2              # the boundary value y(1) = 1 moves to the right side
y = A \ rhs
xs = h .* (1:N)
println("finite differences: max error ", maximum(abs.(y .- sin.(π .* xs ./ 2))))
```

Shooting inherits the high accuracy of RK4 but can be unstable for problems whose solutions grow quickly; finite differences are robust and turn the problem into linear algebra, at second-order accuracy with the three-point stencil.

## 21.6 Partial differential equations: the method of lines

A PDE such as the heat equation ∂u/∂t = D·∂²u/∂x² can be **discretised in space first**, turning it into a large system of ODEs, one per grid point: du/dt = (D/Δx²)·L·u with L the tridiagonal second-difference matrix. Any ODE method then applies. This is the **method of lines**.

The system is stiff: L has eigenvalues down to about −4/Δx², so explicit Euler needs Δt ≤ Δx²/(2D), the famous diffusion stability limit. Refining the grid by 2 forces 4 times as many time steps. **Crank–Nicolson** averages explicit and implicit Euler: (I − (Δt/2)·D·L/Δx²)·uₙ₊₁ = (I + (Δt/2)·D·L/Δx²)·uₙ. It is second order in time, A-stable, and each step costs one tridiagonal solve.

```julia
using LinearAlgebra
D = 1.0; N = 99; dx = 1 / (N + 1)
x = dx .* (1:N)
u0 = sin.(π .* x) .+ 0.5 .* sin.(3π .* x)               # zero at both ends
exact(t) = exp(-π^2 * D * t) .* sin.(π .* x) .+ 0.5 .* exp(-9π^2 * D * t) .* sin.(3π .* x)
L = SymTridiagonal(fill(-2.0, N), fill(1.0, N - 1))
function heat_explicit(u, dt, nsteps)
    for _ in 1:nsteps
        u = u + (D * dt / dx^2) * (L * u)
    end
    return u
end
function heat_cn(u, dt, nsteps)
    r = D * dt / (2dx^2)
    Aimp = SymTridiagonal(1 .+ 2r .* ones(N), -r .* ones(N - 1))     # I - r L
    F = ldlt(Aimp)                                                    # factor once
    for _ in 1:nsteps
        u = F \ (u + r * (L * u))
    end
    return u
end
T = 0.05
println("stability limit dt ≤ dx²/2D = ", dx^2 / (2D))
for dt in (4.9e-5, 5.2e-5)
    n = round(Int, T / dt)
    println("explicit, dt = ", dt, ": error ", round(maximum(abs.(heat_explicit(u0, T / n, n) .- exact(T))); sigdigits=3))
end
for dt in (1e-2, 1e-3, 1e-4)
    n = round(Int, T / dt)
    println("Crank–Nicolson, dt = ", dt, ": error ", round(maximum(abs.(heat_cn(u0, T / n, n) .- exact(T))); sigdigits=3))
end
```

Just above the stability limit the explicit scheme explodes; Crank–Nicolson is stable even with a time step 200 times larger, and its error falls as Δt² until the spatial error (O(Δx²), about 3·10⁻⁵ here) dominates; that is why Δt = 10⁻⁴ is no better than 10⁻³.

## 21.7 In practice: DifferentialEquations.jl

For real work, use the **DifferentialEquations.jl** ecosystem (or its lighter core, OrdinaryDiffEq.jl). It offers hundreds of carefully implemented methods, automatic stiffness detection, event handling, dense output, sensitivity analysis and GPU support, and its solvers are among the fastest anywhere. Its interface mirrors what you built here (display only; it isn't part of the standard library):

```julia norun
using OrdinaryDiffEq
function lorenz!(du, u, p, t)                      # in-place right-hand side
    σ, ρ, β = p
    du[1] = σ * (u[2] - u[1])
    du[2] = u[1] * (ρ - u[3]) - u[2]
    du[3] = u[1] * u[2] - β * u[3]
end
prob = ODEProblem(lorenz!, [1.0, 0.0, 0.0], (0.0, 100.0), (10.0, 28.0, 8 / 3))
sol = solve(prob, Tsit5(); reltol=1e-8, abstol=1e-8)    # adaptive explicit RK, 5th order
sol(42.0)                                               # dense output: the solution at any time
solve(prob, Rodas5P())                                  # a stiff solver, same interface
```

Knowing the ideas behind the choices (order, tolerances, stiffness, conservation) is what lets you pick the right solver and trust its results.

## Exercises

:::exercise A generic in-place RK4 integrator
Write `rk4!(f!, u, t0, t1, n)` that integrates du/dt = f(u, t) from `t0` to `t1` in `n` equal steps, **overwriting `u`** with the final state and returning it. The right-hand side is given in place: `f!(du, u, t)` writes the derivative into `du`. Allocate the stage buffers (`k1`…`k4` and a temporary) **once**, before the loop, so the steps themselves allocate nothing. The tests check accuracy, convergence order and that the loop doesn't allocate in proportion to `n`.

```julia starter
function rk4!(f!, u, t0, t1, n)
    h = (t1 - t0) / n
    du = similar(u)
    t = t0
    for _ in 1:n
        f!(du, u, t)
        u .+= h .* du
        t += h
    end
    return u
end
```

```julia solution
function rk4!(f!, u, t0, t1, n)
    h = (t1 - t0) / n
    k1, k2, k3, k4, tmp = similar(u), similar(u), similar(u), similar(u), similar(u)
    t = t0
    for _ in 1:n
        f!(k1, u, t)
        @. tmp = u + h / 2 * k1
        f!(k2, tmp, t + h / 2)
        @. tmp = u + h / 2 * k2
        f!(k3, tmp, t + h / 2)
        @. tmp = u + h * k3
        f!(k4, tmp, t + h)
        @. u += h / 6 * (k1 + 2k2 + 2k3 + k4)
        t += h
    end
    return u
end
```

```julia tests
function osc!(du, u, t)
    du[1] = u[2]
    du[2] = -u[1]
    return nothing
end
u = [1.0, 0.0]
@check rk4!(osc!, u, 0.0, 2π, 200) === u
@check_close u [1.0, 0.0] tol=1e-7
err(n) = maximum(abs.(rk4!(osc!, [1.0, 0.0], 0.0, 2.0, n) .- [cos(2.0), -sin(2.0)]))
@check 14 < err(50) / err(100) < 18                   # fourth order: ratio ≈ 16
decay!(du, u, t) = (du .= -t .* u; nothing)           # u' = -t u: u(t) = u0 exp(-t²/2)
@check_close rk4!(decay!, [2.0, 3.0], 0.0, 1.0, 100) [2.0, 3.0] .* exp(-0.5) tol=1e-9
v = [1.0, 0.0]
rk4!(osc!, v, 0.0, 1.0, 10)
a1 = @allocated rk4!(osc!, v, 0.0, 1.0, 10)
a2 = @allocated rk4!(osc!, v, 0.0, 1.0, 10_000)
@check a2 <= a1 + 64                                   # allocation doesn't grow with n
check_done()
```

**Line by line.** Five buffers are created with `similar(u)` (same type and size, uninitialised) before the loop. Each stage computes the trial state into `tmp` with a fused broadcast `@.` (Module 6), which writes element by element without temporaries, and then calls `f!` to write the slope into its own buffer. The final update `@. u += …` combines the four slopes in place. Because the loop body allocates nothing, the memory used is the same for 10 steps or 10 000, which the last test checks. Passing `u` back as the return value (the same object, as `===` checks) follows the Julia convention for `!` functions. The starter is Euler's method in disguise: first order, so the error ratio is 2, not 16.
:::

:::exercise Implicit Euler with Newton's method
Write `implicit_euler(f, J, u0, t0, t1, n)` for a general (nonlinear) system: each step solves g(w) = w − uₙ − h·f(w, tₙ₊₁) = 0 for w = uₙ₊₁ by Newton's method, starting from w = uₙ, with the Jacobian of g equal to I − h·J(w, tₙ₊₁), where `J(u, t)` returns the Jacobian matrix of f. Iterate until the Newton update has norm below 1e-12·(1 + ‖w‖) (at most 20 iterations). Return the final state.

```julia starter
using LinearAlgebra
function implicit_euler(f, J, u0, t0, t1, n)
    h = (t1 - t0) / n
    u = copy(u0)
    for k in 1:n
        u = u + h * f(u, t0 + (k - 1) * h)
    end
    return u
end
```

```julia solution
using LinearAlgebra
function implicit_euler(f, J, u0, t0, t1, n)
    h = (t1 - t0) / n
    u = float(copy(u0))
    for k in 1:n
        tn1 = t0 + k * h
        w = copy(u)                                  # initial guess: the previous state
        for _ in 1:20
            g = w - u - h * f(w, tn1)
            dw = (I - h * J(w, tn1)) \ g             # Newton: solve G'(w) dw = g
            w -= dw
            norm(dw) <= 1e-12 * (1 + norm(w)) && break
        end
        u = w
    end
    return u
end
```

```julia tests
using LinearAlgebra
A = [-1.0 0.0; 999.0 -1000.0]
u = implicit_euler((u, t) -> A * u, (u, t) -> A, [1.0, 0.0], 0.0, 2.0, 100)   # h = 0.02, explicit Euler explodes here
@check all(isfinite, u)
@check_close u [exp(-2.0), exp(-2.0)] tol=5e-3
# nonlinear and stiff: u' = -1000 (u - cos t) - sin t, solution u = cos t after the transient
f(u, t) = [-1000 * (u[1] - cos(t)) - sin(t)]
Jf(u, t) = fill(-1000.0, 1, 1)
@check_close implicit_euler(f, Jf, [1.0], 0.0, 1.0, 50)[1] cos(1.0) tol=1e-4
# genuinely nonlinear: u' = -u³, u(0) = 1, exact u = 1/sqrt(1 + 2t)
uc = implicit_euler((u, t) -> -u .^ 3, (u, t) -> Diagonal(-3 .* u .^ 2), [1.0], 0.0, 1.0, 2000)
@check_close uc[1] 1 / sqrt(3) tol=1e-4
e1 = abs(implicit_euler((u, t) -> -u .^ 3, (u, t) -> Diagonal(-3 .* u .^ 2), [1.0], 0.0, 1.0, 100)[1] - 1 / sqrt(3))
e2 = abs(implicit_euler((u, t) -> -u .^ 3, (u, t) -> Diagonal(-3 .* u .^ 2), [1.0], 0.0, 1.0, 200)[1] - 1 / sqrt(3))
@check 1.8 < e1 / e2 < 2.2                                   # first order
check_done()
```

**Line by line.** For each step the unknown is w = uₙ₊₁. The residual g(w) = w − uₙ − h·f(w, tₙ₊₁) vanishes at the implicit Euler solution, and its Jacobian is I − h·J. Newton's update solves that linear system with `\` (Module 19) and subtracts the correction. Starting from the previous state is a good guess because states change little per step, so two or three iterations usually suffice. For a linear f, Newton converges in a single iteration, and the method reduces to the `lu`-based version in 21.3. On the stiff test problems the step h = 0.02 is ten times beyond the explicit stability limit, and the solution is still accurate; on u′ = −u³ the error halves when h halves, confirming first order. The starter is explicit Euler, which explodes on the first test.
:::

## Challenge questions

**1.** You integrate the solar system for 10⁹ years with an adaptive RK45 at a tight tolerance and find that Earth's orbit slowly spirals outwards. With velocity Verlet at a fixed step the energy stays bounded. Why can a "worse" (lower-order) method be better here, and when would you still prefer RK45?

:::answer Answer
Every non-symplectic method, however accurate, makes errors that systematically pump energy in or out, so the error accumulates linearly (or worse) over 10⁹ years. A symplectic method exactly conserves a modified Hamiltonian close to the true one, so its energy error is bounded and orbits don't drift, even though its phase error still grows. (Varying the step size, as an adaptive method does, generally destroys the symplectic property.) Prefer an adaptive high-order method for short or moderate times when you need high accuracy of the trajectory itself, for dissipative or non-Hamiltonian systems, or when close encounters demand variable steps (then use specialised symplectic methods with regularisation).
:::

**2.** The explicit scheme for the heat equation is stable for Δt ≤ Δx²/(2D). Your colleague halves Δx to improve accuracy and finds the code 8 times slower. Explain the factor 8, and what you would change.

:::answer Answer
Halving Δx doubles the number of grid points (2× work per step) and quarters the maximum stable Δt (4× more steps): 8× in one dimension, and 16× in two or 32× in three, because each dimension doubles the points. Use an implicit method (Crank–Nicolson or backward Euler), whose step size is chosen for accuracy, typically Δt ∝ Δx; each step then costs one sparse (here tridiagonal) solve, which is O(N) in 1D.
:::

**3.** How can you check that your ODE solver is implemented correctly when the exact solution isn't known?

:::answer Answer
(1) Measure the convergence order: compute with step sizes h, h/2, h/4 and check that the differences between successive results shrink by 2ᵖ (Richardson). (2) Check invariants: energy, momentum, mass or probability should be conserved (or dissipated at a known rate). (3) Use the **method of manufactured solutions**: choose a solution, compute the source term it implies, add that to the equation, and check that the solver reproduces your chosen solution at the expected order. (4) Compare with a trusted library solver at tight tolerance.
:::

## Module project: planetary orbits

**Goal.** Integrate the Kepler problem, a planet around a fixed star (units with GM = 1): r″ = −r/|r|³. For an orbit of eccentricity e the energy E = |v|²/2 − 1/|r| and the angular momentum L = x·v_y − y·v_x are conserved, and the period is 2π for semi-major axis a = 1.

1. Integrate 1000 orbits of a mildly eccentric orbit (e = 0.5) with fixed-step **RK4** and with **velocity Verlet**, using the same number of force evaluations, and track the energy and angular-momentum errors.
2. Implement the adaptive **Dormand–Prince 5(4)** pair and integrate a very eccentric orbit (e = 0.95), where the planet whips around the star at perihelion; compare its cost and accuracy with fixed-step RK4.
3. Add the leading relativistic correction to the force, r″ = −r/|r|³·(1 + 3L²/(c²|r|²)), with an exaggerated 1/c², and measure the **perihelion precession** per orbit; compare with the prediction Δφ = 6π/(c²a(1 − e²)).

:::answer Full solution with line-by-line explanation
```julia
using LinearAlgebra
fix(x, d) = round(x; digits=d)          # fixed decimals, for printing
sig(x, d) = round(x; sigdigits=d)       # significant digits

# State as a tuple (x, y, vx, vy): no allocation, everything in registers.
accel(x, y, k) = (r2 = x^2 + y^2; r = sqrt(r2); s = -(1 + k / r2) / (r2 * r); (s * x, s * y))
energy(x, y, vx, vy) = (vx^2 + vy^2) / 2 - 1 / sqrt(x^2 + y^2)
angmom(x, y, vx, vy) = x * vy - y * vx
"Start at perihelion of an orbit with a = 1 and eccentricity e."
perihelion(e) = (1 - e, 0.0, 0.0, sqrt((1 + e) / (1 - e)))

function rhs(u, k)
    ax, ay = accel(u[1], u[2], k)
    return (u[3], u[4], ax, ay)
end
add(u, h, k) = ntuple(i -> u[i] + h * k[i], 4)

function rk4_kepler(u, h, n; k=0.0)
    for _ in 1:n
        k1 = rhs(u, k)
        k2 = rhs(add(u, h / 2, k1), k)
        k3 = rhs(add(u, h / 2, k2), k)
        k4 = rhs(add(u, h, k3), k)
        u = ntuple(i -> u[i] + h / 6 * (k1[i] + 2k2[i] + 2k3[i] + k4[i]), 4)
    end
    return u
end
function verlet_kepler(u, h, n; k=0.0)
    x, y, vx, vy = u
    ax, ay = accel(x, y, k)
    for _ in 1:n
        vx += h / 2 * ax; vy += h / 2 * ay
        x += h * vx;      y += h * vy
        ax, ay = accel(x, y, k)
        vx += h / 2 * ax; vy += h / 2 * ay
    end
    return (x, y, vx, vy)
end

# ---- 1. long-time conservation, equal work: RK4 uses 4 force evaluations per step ----
u0 = perihelion(0.5)
E0, L0 = energy(u0...), angmom(u0...)
steps_per_orbit_verlet = 400
println("e = 0.5, 400 force evaluations per orbit")
println("  orbits   RK4 |ΔE|     Verlet |ΔE|   RK4 |ΔL|     Verlet |ΔL|")
ur, uv = u0, u0
done = 0
for orbits in (1, 10, 100, 1000)
    global ur, uv, done
    nv = (orbits - done) * steps_per_orbit_verlet
    ur = rk4_kepler(ur, 2π / (steps_per_orbit_verlet ÷ 4), nv ÷ 4)
    uv = verlet_kepler(uv, 2π / steps_per_orbit_verlet, nv)
    done = orbits
    println(lpad(orbits, 8), "   ", join(rpad.(sig.((abs(energy(ur...) - E0), abs(energy(uv...) - E0),
            abs(angmom(ur...) - L0), abs(angmom(uv...) - L0)), 3), 12), " "))
end

# ---- 2. adaptive Dormand–Prince 5(4) ----
const A = ((1 / 5,), (3 / 40, 9 / 40), (44 / 45, -56 / 15, 32 / 9),
           (19372 / 6561, -25360 / 2187, 64448 / 6561, -212 / 729),
           (9017 / 3168, -355 / 33, 46732 / 5247, 49 / 176, -5103 / 18656),
           (35 / 384, 0.0, 500 / 1113, 125 / 192, -2187 / 6784, 11 / 84))
const B4 = (5179 / 57600, 0.0, 7571 / 16695, 393 / 640, -92097 / 339200, 187 / 2100, 1 / 40)
lincomb(u, h, ks, cs) = ntuple(i -> u[i] + h * sum(cs[j] * ks[j][i] for j in eachindex(cs)), 4)

function dopri(u, T; k=0.0, rtol=1e-10, atol=1e-12)
    t, h = 0.0, 1e-3
    k1 = rhs(u, k)
    nf, nacc, nrej = 1, 0, 0
    while t < T
        h = min(h, T - t)
        ks = (k1,)
        for row in A                                      # six more stages; the last gives the 5th-order u
            ks = (ks..., rhs(lincomb(u, h, ks, row), k))
        end
        nf += 6
        u5 = lincomb(u, h, ks[1:6], A[6])                 # = the state at which stage 7 was evaluated
        u4 = lincomb(u, h, ks, B4)
        err = sqrt(sum(((u5[i] - u4[i]) / (atol + rtol * max(abs(u[i]), abs(u5[i]))))^2 for i in 1:4) / 4)
        if err <= 1
            t += h; u = u5; k1 = ks[7]; nacc += 1          # FSAL: stage 7 is the next stage 1
        else
            nrej += 1
        end
        h *= min(5.0, max(0.2, 0.9 * err^(-1 / 5)))
    end
    return u, nf, nacc, nrej
end

e = 0.95
u0 = perihelion(e)
E0 = energy(u0...)
ua, nf, nacc, nrej = dopri(u0, 10 * 2π)
println("\ne = 0.95, 10 orbits\nDormand–Prince: ", nacc, " steps (", nrej, " rejected), ", nf, " evaluations, |ΔE| = ",
        sig(abs(energy(ua...) - E0), 3), ", position error ", sig(hypot(ua[1] - u0[1], ua[2] - u0[2]), 3))
for n_per_orbit in (500, 2000, 8000)
    ufix = rk4_kepler(u0, 2π / n_per_orbit, 10n_per_orbit)
    println("RK4, ", lpad(n_per_orbit, 4), " steps/orbit: ", lpad(40n_per_orbit, 6), " evaluations, |ΔE| = ",
            sig(abs(energy(ufix...) - E0), 3), ", position error ", sig(hypot(ufix[1] - u0[1], ufix[2] - u0[2]), 3))
end

# ---- 3. perihelion precession with a 1/r³-type correction ----
function perihelion_angles(u, h, norbits; k)
    x, y, vx, vy = u
    angles = Float64[]
    rprev2, rprev = Inf, hypot(x, y)
    xp, yp = x, y
    ax, ay = accel(x, y, k)
    nsteps = round(Int, norbits * 2π / h * 1.05)
    for _ in 1:nsteps
        vx += h / 2 * ax; vy += h / 2 * ay
        x += h * vx;      y += h * vy
        ax, ay = accel(x, y, k)
        vx += h / 2 * ax; vy += h / 2 * ay
        r = hypot(x, y)
        if rprev < rprev2 && rprev < r              # the previous point was a local minimum of r
            push!(angles, atan(yp, xp))
        end
        rprev2, rprev, xp, yp = rprev, r, x, y
    end
    return angles
end
e, inv_c2 = 0.5, 1e-3
u0 = perihelion(e)
L = angmom(u0...)
k = 3 * L^2 * inv_c2
ang = perihelion_angles(u0, 2π / 20000, 10; k)
Δφ = (ang[end] - ang[1]) / (length(ang) - 1)
println("\nprecession per orbit: measured ", fix(Δφ, 5), " rad, predicted 6π/(c²a(1-e²)) = ", fix(6π * inv_c2 / (1 - e^2), 5), " rad")
```

**Results.**

- **Conservation.** At equal cost, RK4's energy and angular-momentum errors grow linearly with the number of orbits, reaching 1.5·10⁻² and 4·10⁻³ after 1000 orbits. Verlet's energy error oscillates within a band of a few times 10⁻⁴ (its value at any instant depends on where on the orbit the planet is) and doesn't grow, and its angular momentum is conserved to rounding error. Velocity Verlet conserves L exactly (up to rounding) for any central force, because each "kick" is parallel to r and each "drift" is parallel to v.
- **Eccentric orbit.** The adaptive Dormand–Prince integrator reaches an energy error of 5·10⁻⁹ with about 25 000 evaluations for 10 orbits, concentrating its steps near perihelion, where the speed is about 6 times the mean. Fixed-step RK4 with the same budget is useless (the planet is thrown out of orbit), and even with 320 000 evaluations its error is still 2·10⁻⁵, because its step must be small enough for perihelion *everywhere* on the orbit.
- **Precession.** With 1/c² = 10⁻³ the orbit's perihelion advances by about 0.0254 rad per orbit, matching the first-order prediction 6π/(c²a(1 − e²)) = 0.0251 to about 1 %. The difference is of the size expected from the terms of second order in 1/c² that the formula neglects, and from locating the minimum of r only to the nearest step. For Mercury, with the real c, the same formula gives the famous 43 arc-seconds per century.

**Line by line.**

- The state is an `NTuple{4,Float64}`: tuples are immutable isbits values (Module 16), so `rhs`, `add` and the RK stages allocate nothing and the compiler keeps them in registers. `ntuple(i -> …, 4)` builds the combination component-wise with the length known at compile time.
- `accel` includes the correction term through `k = 3L²/c²`; with `k = 0` it is plain Newtonian gravity.
- In part 1, both methods get 400 force evaluations per orbit: Verlet takes 400 steps of 2π/400, RK4 takes 100 steps of 2π/100. The results are accumulated incrementally (`done`), continuing from the previous state instead of restarting.
- `dopri` stores the Butcher tableau as nested tuples; `lincomb` forms u + h·Σcⱼkⱼ for any row. The seventh stage is evaluated at the fifth-order solution itself (the last row of A equals the fifth-order weights), which is why it can be reused as the first stage of the next step (FSAL). The error is the scaled RMS norm of the difference between the fifth- and fourth-order solutions, and the step-size exponent is 1/5 because the error estimate is of fourth order.
- The position error after 10 periods is a strict test: any phase error moves the planet along its orbit, so it grows faster than the energy error.
- `perihelion_angles` runs Verlet with a fine step and records the polar angle whenever r has just passed through a local minimum; the average change in that angle per orbit is the precession. A finer step or a parabolic interpolation of the minimum would sharpen the estimate further.
:::
