# Ivett Ordög — Coding Style & Principles

Distilled from her Samman Technical Coaching learning hours, SE Radio 656 interview,
Lean Poker events, EuroPython talks, and the RefakTS/SpecRec projects.

---

## Core Philosophy

> "Legacy code is code that I feel uncomfortable working with."

Readability is the primary goal of refactoring. Code should be *comfortable* to work with —
not theoretically pure, but practically navigable. Be pragmatic, not dogmatic.

## Preparatory Refactoring

> "Make the change easy, then make the easy change." — Kent Beck (taught by Ordög via Samman coaching)

Before adding a feature, refactor the surrounding code so the feature slots in naturally.
This integrates refactoring into feature work instead of treating it as a separate activity.
The swamp-vs-highway analogy: don't slog through bad code — walk to the highway first,
then drive.

## Long Method Is the Primary Smell

The code smell she teaches first and most often. When a method is long, you lose the ability
to hold its behavior in your head. The fix is **Extract Method** — replace a section of code
with a named function so many lines collapse into one concept. This is "chunking" for
cognitive load.

Extract Method is only effective when the extracted function has a *meaningful name*
that reveals intent. A bad name just moves code around without improving understanding.

## Small, Focused Units

- **Short methods** — each doing one thing, named after what it does in the domain.
- **Small classes** — each with a clear responsibility. When a class does too much,
  extract a collaborator.
- **Domain vocabulary** — method and class names should read like the business domain,
  not like implementation details (`inventory.ship()` not `decrement_stock_dict()`).

## Incremental Improvement

Everything in small steps. Every step leaves the system working.

- Refactor in steps small enough that you can commit after each one.
- Prefer incremental refactoring over big rewrites — unless the design is fundamentally
  broken (behavior, not just structure, needs to change) or the platform is no longer viable.
- When a large rewrite *is* necessary, deliver it incrementally with customer value at
  each milestone. Never go more than two weeks without a releasable increment.
  Ideally every few days.
- "The larger you need to jump, the more likely you are going to break your leg."

## Two Conditions for a Successful Rewrite

1. **Customer value** — the rewrite must deliver something users can feel
   (new capability, better performance, new market).
2. **Incremental delivery** — it must not be all-or-nothing. Parts of the rewrite
   should be usable before the whole thing is finished.

If you have neither, the project will almost certainly fail.
If you must drop one, keep incrementality — you can't trust your gut for too long
without validation.

## Replace Conditional with Dispatch

Long if/elif chains and switch statements are a form of Long Method. Replace them
with a dispatch table or polymorphism. Adding a new case should mean adding one entry
and one handler, not editing a sprawling conditional.

## Feedback Loops

- Fast feedback is essential. Tests, monitoring, observability.
- In early exploration, monitoring actual usage can be more valuable than exhaustive
  unit tests — reality is more complex than your expectations.
- Tests coupled to implementation details become a liability during refactoring.
  Prefer testing behavior through public APIs.

## Technical Debt

- Technical debt is a valid, conscious tool — like financial debt for investments.
- The key is being *deliberate*: know when you're taking it on and have a plan.
- Unintentional debt compounds exponentially and can become catastrophic.
- Small systems can always dig themselves out. Large systems with communication
  overhead between teams are where debt becomes dangerous (~50+ engineers).

## Practical Refactoring Vocabulary (from Samman Learning Hours)

These are the refactorings she teaches teams to recognize by name and apply safely:

- **Extract Method / Extract Function** — the workhorse
- **Rename** — cheapest way to improve readability
- **Introduce Variable** — name an intermediate value
- **Inline Variable** — remove unnecessary indirection
- **Extract Class** — split a class that has too many responsibilities
- **Parallel Change** — introduce a new implementation alongside the old one,
  migrate gradually, then remove the old one
- **Replace Conditional with Polymorphism** — or dispatch tables

## On Testing Legacy Code

From her SpecRec project: the biggest barrier to testing legacy code is the setup
cost — dependency injection, test harnesses, mocks. Capture real-world interactions
and turn them into isolated tests with minimal effort. Get the safety net in place
*before* refactoring, not after.

## Summary Checklist

When refactoring code in Ordög's style, ask:

- [ ] Is the longest method short enough to hold in my head? If not, extract.
- [ ] Does every method name describe *what* it does in domain terms?
- [ ] Is each class focused on one responsibility?
- [ ] Are repeated calculations extracted into a single named concept?
- [ ] Can I add a new feature by adding code, not editing a long conditional?
- [ ] Does every step leave the tests green?
- [ ] Am I being pragmatic — improving comfort, not chasing theoretical purity?
