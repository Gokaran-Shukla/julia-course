## Study plan and how the course is weighted

The course runs to about **260 hours** and is deliberately **unequal**. Julia is easy to start and hard to master: what separates code that is merely correct from code that is fast, generic and composable is a handful of ideas used everywhere: **the type system, multiple dispatch, type stability and allocation-free inner loops, and working with arrays without copying them**. Parts II and III carry the most weight; Part IV puts them to work on real numerical methods, and the capstones combine everything.

| Part | Modules | Level | Hours | Share |
|---|---|---|---|---|
| I · Foundations | 01–06 | Beginner | 50 h | 19% |
| II · The Julia Way ★ | 07–13 | Intermediate | 61 h | 24% |
| III · Performance ★ | 14–18 | Advanced | 46 h | 18% |
| IV · Scientific Computing ★ | 19–24 | Advanced | 54 h | 21% |
| V · Data and Interoperability | 25–26 | Advanced | 14 h | 5% |
| VI · Capstones and Practice | 27–29 | Expert | 34 h | 13% |

**Choose a pace**

| Pace | Daily time | Finishes in | Suggested rhythm |
|---|---|---|---|
| Steady | 1 h/day | about 8 months | one section a day, the module project at the weekend |
| Focused | 2 h/day | about 4 months | one module per 4 days |
| Intensive | 5 h/day | about 7 weeks | one module per 2 days, project included |

**The method that works**

1. **Predict, then run.** Before pressing ▶ Run, write down what you expect the program to print. Wrong predictions are where learning happens.
2. **Break things on purpose.** Call a function with the wrong type, index past the end of an array, make a variable change type inside a loop, and read the error or the timing. Julia's error messages tell you exactly which method was missing and which ones exist.
3. **Step through every 🧠 memory diagram** until bindings, mutation, aliasing and array layout are second nature.
4. **Solve every auto-graded exercise:** press ▶ Run tests until all pass, then read the line-by-line walkthrough even if you passed.
5. **Quizzes are not optional.** Retry until you are correct *and* can explain why each wrong option is wrong.
6. **Build each module project yourself first.** Open the solution only to compare, then type it in and run it.
7. **Install Julia too** with [juliaup](https://github.com/JuliaLang/juliaup) and work in the REPL and in VS Code alongside the course. The online runner starts a fresh Julia for every run, so it can't show how pleasant an interactive session is, and it has a 20-second limit and a single thread. A few heavier examples, marked *heavy*, may exceed that limit online; they run in seconds locally. Your own machine has none of these restrictions, plus the whole package ecosystem.
8. **Spaced repetition:** once a week, do 20 questions in the [Practice Arena](arena.html), drawn from your review deck.

**Prerequisites:** none for Part I, though some programming experience helps. Parts III–VI assume Parts I–II. Part IV assumes first-year university calculus and linear algebra.

**About the code in this course.** Every example is **plain Julia 1.11 using only the standard library**, so it runs in the browser exactly as on your machine. Where the real-world answer is a package (DifferentialEquations.jl, Plots.jl, DataFrames.jl, …), the module builds the idea from scratch first and then shows the package as display-only code. Each run is a fresh process: the first call of every function includes its compilation time (Module 1 explains why), so timings in examples always call a function once before measuring it.
