# Coverage: Multithreading and Concurrency Basics (mtc-001 to mtc-076)

Every concept the source teaches, by section, and the question(s) that test it.
mtc-001 to mtc-064 come from batch practice-multithreading; mtc-065 to mtc-076
from this batch. No two questions test the same point.

## Concurrency and parallelism
- Single core: concurrent but not parallel (time slicing): mtc-001
- Concurrency helps while a task waits for I/O: mtc-002
- CPU-bound work gains nothing from threads on one core: mtc-003
- Concurrency is design, parallelism is execution: mtc-004

## Processes and threads
- Process isolation and fault containment: mtc-005
- What threads share (globals, statics) and own (stack locals): mtc-006
- Threads share memory, processes need IPC: mtc-007
- Shared state brings the duty to synchronise: mtc-008
- Process creation is heavyweight, thread creation is cheap: mtc-065

## Thread lifecycle
- A thread starts when std::thread is constructed: mtc-009
- Any callable (function, lambda, function object) plus arguments: mtc-066
- Output order across threads is not deterministic: mtc-010
- Destroying a joinable std::thread calls std::terminate: mtc-011
- join() blocks the calling thread: mtc-012
- joinable() after join() and detach(): mtc-013
- Detached thread with dangling references: mtc-014
- Detached threads end with the process: mtc-015
- When to join rather than detach: mtc-016
- An exception escaping the thread function terminates; join() does not pass it on: mtc-067
- Join order does not matter for correctness: mtc-068

## RAII thread management
- Exception before join() without RAII: mtc-017
- scoped_thread joins on every exit path: mtc-018
- Why the destructor checks joinable(): mtc-019
- Why copying is deleted (single owner): mtc-020

## Promises and futures
- get() blocks until the value is set: mtc-021
- set_exception() and get() rethrowing: mtc-022
- A promise can be satisfied only once: mtc-023
- Promise lifetime and broken_promise: mtc-024
- std::future is move-only: mtc-025
- get() can be called only once: mtc-026
- Moving a large value into set_value(): mtc-069

## std::async
- std::launch::deferred runs inside get(): mtc-027
- The default policy may defer: mtc-028
- A deferred task never runs without get()/wait(): mtc-029
- A discarded std::async future blocks in its destructor: mtc-030
- wait() does not rethrow; get() does: mtc-031
- What std::async replaces (promise, join): mtc-070
- std::launch::async guarantees asynchrony, not parallelism: mtc-071

## Data races
- ++ is load, add, store; lost updates: mtc-032
- Passing test runs prove nothing: mtc-033
- A debug print hides the race: mtc-034
- A reader racing a writer is a data race: mtc-035
- Concurrent reads alone are safe: mtc-036

## Mutexes and lock_guard
- Every thread must lock the same mutex: mtc-037
- lock_guard unlocks on every path: mtc-038
- Keep slow work out of the critical section: mtc-039
- Unlocked reads of locked writes still race: mtc-040
- Lock-order deadlock: mtc-041

## std::unique_lock
- std::defer_lock: mtc-042
- Unlocking early: mtc-043
- The destructor unlocks only if it owns the lock: mtc-044
- condition_variable::wait() needs unique_lock: mtc-045
- Transferring lock ownership by moving a unique_lock: mtc-072

## std::shared_mutex
- Shared (read) and exclusive (write) modes: mtc-046
- Writing under a shared lock is a data race: mtc-047
- When shared_mutex pays off: mtc-048
- Readers using unique_lock gain nothing: mtc-073

## Condition variables
- Polling with a mutex wastes CPU: mtc-049
- wait() releases and relocks the mutex: mtc-050
- A notification before the wait is lost without a predicate: mtc-051
- Setting the flag without the lock loses the wake-up: mtc-052
- notify_one() versus notify_all(): mtc-053
- Notifying after unlocking is fine: mtc-054
- Spurious wake-ups: recheck the condition: mtc-074
- After notify_all(), waiters reacquire the mutex one at a time: mtc-075

## Atomic operations
- fetch_add is an indivisible read-modify-write: mtc-055
- x = x + 1 on an atomic is a separate load and store: mtc-056
- std::atomic<bool> stop flag (not volatile): mtc-057
- relaxed versus release/acquire for publishing data: mtc-058
- Atomics do not protect an invariant across variables: mtc-059

## AI-assisted coding
- A sentinel value breaks the queue abstraction: mtc-060
- The wait predicate must include the closed flag: mtc-061
- std::optional to signal closed and empty: mtc-062
- Observers lock the same (mutable) mutex: mtc-063
- Check-then-act race between empty() and pop(): mtc-064
- Prompt with explicit requirements, then review: mtc-076

## Deliberately not tested
- The ~20 ms perception figure, naming conventions, Copilot UI steps: trivia.
- noexcept on observers that lock a mutex: no single defensible answer.
- Material outside the source (std::jthread, recursive locking, writer starvation).
