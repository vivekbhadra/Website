# Practice set "Multithreading and Concurrency Basics", part 4: 12 more questions on
# concepts the first 64 do not test yet (see coverage.md).

q("Processes and threads","Easy","C++11+","A server starts a new process for every incoming request, and profiling shows much of its time goes into creating them. A colleague proposes a thread per request instead. Why is creating a thread usually much cheaper?",
"",
"No new address space or page tables must be built",
["Threads are scheduled by the C++ runtime, not the OS","A thread needs no stack of its own","A thread always runs on a core of its own"],
"A process is a heavyweight structure: the operating system must give it its own address space with page tables and its own set of open files and other resources. A new thread lives inside the existing process, so it shares all of these and needs little more than its own stack, registers and scheduling entry. A std::thread is an ordinary operating system thread, which the OS schedules like any other and which shares cores with everything else. The price is isolation: requests handled by threads can corrupt each other's data, so their shared state must be synchronised.",
None)

q("Thread lifecycle","Easy","C++11+","Flusher is a function object that writes queued log lines every interval_ms milliseconds. Which line starts a thread that runs it with an interval of 500?",
r"""struct Flusher {
    void operator()(int interval_ms) const;
};

Flusher f;""",
"std::thread t(f, 500);",
["std::thread t(f(500));","std::thread t(&f, 500);","std::thread t(500, f);"],
"std::thread accepts any callable, a function, a lambda or a function object such as Flusher, followed by the arguments for it; the new thread then calls its own copy of f with 500. std::thread t(f(500)); calls the function object at once on the current thread and tries to start a thread from its void result, which does not compile. A pointer to the object is not callable, and the callable must come first, followed by its arguments.",
[("out", r"""#include <iostream>
#include <thread>
struct Flusher { void operator()(int interval_ms) const { std::cout << "flush every " << interval_ms; } };
int main(){ Flusher f; std::thread t(f, 500); t.join(); }""", "flush every 500"),
 ("fail", r"""#include <thread>
struct Flusher { void operator()(int) const {} };
int main(){ Flusher f; std::thread t(f(500)); t.join(); }""", None),
 ("fail", r"""#include <thread>
struct Flusher { void operator()(int) const {} };
int main(){ Flusher f; std::thread t(&f, 500); t.join(); }""", None),
 ("fail", r"""#include <thread>
struct Flusher { void operator()(int) const {} };
int main(){ Flusher f; std::thread t(500, f); t.join(); }""", None)])

q("Thread lifecycle","Medium","C++11+","parse() throws std::runtime_error on a malformed record. To log such errors, the developer wraps join() in a try block. What happens when a malformed record arrives?",
r"""void worker() {
    parse(next_record());      // throws std::runtime_error
}

int main() {
    std::thread t(worker);
    try {
        t.join();
    } catch (const std::exception& e) {
        log_error(e.what());
    }
}""",
"The program terminates; the handler never runs",
["join() rethrows it in main(), where it is logged","The worker ends quietly and main() carries on","Only the worker thread is terminated"],
"An exception must not leave a thread's initial function: when one escapes worker(), std::terminate() is called and the whole program ends. join() only waits for the thread; it never passes the worker's exception on, so the try block in main() cannot catch it, and there is no way to end just the one thread like this. To report the error to main(), catch it inside the worker and hand it over with a std::promise and set_exception(), or run the task with std::async, whose future's get() rethrows it.",
("abort", r"""#include <iostream>
#include <stdexcept>
#include <thread>
void parse(int){ throw std::runtime_error("malformed"); }
void worker(){ parse(1); }
int main(){
    std::thread t(worker);
    try { t.join(); } catch (const std::exception& e) { std::cout << "caught " << e.what(); }
}""", None))

q("Thread lifecycle","Medium","C++11+","Each worker fills its own slice of results. Worker 2 (the last one started) is the fastest and finishes long before worker 0. What is the effect of joining the workers in the order they were started?",
r"""std::vector<std::thread> workers;
for (int i = 0; i < 3; ++i)
    workers.emplace_back(fill_slice, i);

for (auto& t : workers)
    t.join();

use(results);""",
"None: main continues once all three are done",
["Worker 2's results are lost, as nobody was waiting","Worker 2 cannot finish until worker 0 is joined","Joining a thread that has finished throws"],
"join() waits for one particular thread to finish, and returns at once if it has already finished. Worker 2 runs to completion whenever the scheduler lets it, independently of when anyone joins it; its writes to results stay in memory, and its join makes them visible to main(). The loop therefore ends when the slowest worker ends, which is the earliest that use(results) could safely run anyway, so the order costs nothing. What must not happen is skipping a join: destroying the vector would then destroy a joinable thread and call std::terminate().",
("out", r"""#include <chrono>
#include <iostream>
#include <thread>
#include <vector>
int results[3];
void fill_slice(int i){ std::this_thread::sleep_for(std::chrono::milliseconds(300 - 140 * i)); results[i] = i + 1; }
int main(){
    std::vector<std::thread> workers;
    for (int i = 0; i < 3; ++i) workers.emplace_back(fill_slice, i);
    for (auto& t : workers) t.join();
    std::cout << results[0] << results[1] << results[2];
}""", "123"))

q("Promises and futures","Medium","C++11+","The main thread hands about 16 MB of samples to a worker through a promise and never uses the vector again. Profiling shows a large copy inside set_value(). What is the right fix?",
r"""std::vector<double> samples = capture();    // about 2 million values
data_promise.set_value(samples);""",
"data_promise.set_value(std::move(samples));",
["In the worker, write std::move(data_future.get())","Reserve the vector's capacity before set_value()","Nothing: set_value() never copies its argument"],
"set_value(samples) receives the vector as an lvalue, so it copies all of it into the shared state. Because main() does not use samples afterwards, std::move(samples) lets set_value() move it instead, which hands over the buffer in constant time and leaves samples valid but unspecified. The copy happens when the value is stored, so nothing the worker does can undo it, and get() already moves the result out of the shared state. Reserving capacity has no effect on the copy.",
("out", r"""#include <future>
#include <iostream>
#include <vector>
int main(){
    std::vector<double> a(1000, 1.0), b(1000, 2.0);
    const double* pa = a.data(); const double* pb = b.data();
    std::promise<std::vector<double>> p1, p2;
    auto f1 = p1.get_future(); auto f2 = p2.get_future();
    p1.set_value(a);              // copies: a new buffer
    p2.set_value(std::move(b));   // moves: the same buffer
    std::cout << (f1.get().data() == pa) << (f2.get().data() == pb);
}""", "01"))

q("std::async","Easy","C++11+","A colleague replaces a std::thread and a std::promise with one call: auto f = std::async(std::launch::async, compute_checksum, path). Which part of the old code is no longer needed?",
"",
"The promise and the explicit join()",
["The future: async returns the checksum itself","Nothing: async still needs a promise to fill","Exception handling: async tasks cannot throw"],
"std::async starts the task, creates the shared state that a promise would have filled, stores the function's return value or exception in it and returns the matching std::future. The future is still needed, because get() is how the result is received. get() also rethrows any exception the task threw, so errors still need handling. With std::launch::async there is no thread to join by hand: get(), or failing that the future's destructor, waits for the task to finish.",
("out", r"""#include <future>
#include <iostream>
#include <stdexcept>
#include <string>
unsigned long compute_checksum(const std::string& p){ if (p.empty()) throw std::runtime_error("no file"); unsigned long s = 0; for (char c : p) s += static_cast<unsigned char>(c); return s; }
int main(){
    auto f = std::async(std::launch::async, compute_checksum, std::string("ab"));
    std::cout << f.get() << ' ';
    auto g = std::async(std::launch::async, compute_checksum, std::string());
    try { g.get(); } catch (const std::runtime_error& e) { std::cout << e.what(); }
}""", "195 no file"))

q("std::async","Medium","C++11+","A team guideline says: \"Always pass std::launch::async to std::async to guarantee true parallel execution.\" The same code also runs on a single-core embedded board. What does std::launch::async actually guarantee?",
"",
"The task runs as if on a new thread, concurrently",
["The task runs in parallel on another core","The task runs to completion before async() returns","The task runs only once get() is called"],
"std::launch::async means the task runs asynchronously, as if on a new thread of execution, so it makes progress while the caller carries on; without it the implementation may defer the task. Whether two threads execute at the same instant depends on the hardware: on a single core they are interleaved by the scheduler, which is concurrency, not parallelism. Running inside get() is what std::launch::deferred does, and async() never waits for an asynchronous task before returning. The guideline is right to insist on std::launch::async when work must overlap; only the word parallel is wrong.",
("out", r"""#include <atomic>
#include <chrono>
#include <future>
#include <iostream>
#include <thread>
std::atomic<bool> started{false};
std::thread::id task_id;
void task(){ task_id = std::this_thread::get_id(); started = true; }
int main(){
    auto f = std::async(std::launch::async, task);
    for (int i = 0; i < 500 && !started; ++i) std::this_thread::sleep_for(std::chrono::milliseconds(10));
    bool before_get = started;
    f.get();
    std::cout << before_get << (task_id != std::this_thread::get_id());
}""", "11"))

q("std::unique_lock","Medium","C++11+","lock_table() lets a caller make several changes to table as one critical section. Does the caller hold m while it updates table?",
r"""std::mutex m;
std::map<std::string, int> table;   // guarded by m

std::unique_lock<std::mutex> lock_table() {
    std::unique_lock<std::mutex> lk(m);
    return lk;
}

// caller
auto lk = lock_table();
table["a"] = 1;
table["b"] = 2;""",
"Yes: the lock's ownership moves to the caller's lk",
["No: the local lk is destroyed at return, unlocking m","No: it does not compile, as unique_lock cannot be copied","Yes, but m is unlocked twice at the end"],
"std::unique_lock is movable, and returning a local by value moves it (or elides the move altogether), so ownership of the locked mutex passes to the caller's lk. m stays locked across the return and is released once, when the caller's lk is destroyed; the moved-from local owns nothing, so its destructor releases nothing. No copy is involved, so the code compiles. std::lock_guard is neither copyable nor movable, so it cannot hand a held lock to another owner; transferring ownership between scopes is one of the things std::unique_lock exists for.",
("out", r"""#include <iostream>
#include <map>
#include <mutex>
#include <string>
#include <thread>
std::mutex m;
std::map<std::string, int> table;
std::unique_lock<std::mutex> lock_table(){ std::unique_lock<std::mutex> lk(m); return lk; }
bool free_now(){ bool got = false; std::thread t([&]{ got = m.try_lock(); if (got) m.unlock(); }); t.join(); return got; }
int main(){
    {
        auto lk = lock_table();
        table["a"] = 1; table["b"] = 2;
        std::cout << lk.owns_lock() << free_now();
    }
    std::cout << free_now();
}""", "101"))

q("std::shared_mutex","Medium","C++17+","A configuration cache switched from std::mutex to std::shared_mutex, but under a read-heavy load its throughput did not improve at all. What is the cause?",
r"""std::shared_mutex m;
Config cfg;

Config read_config() {
    std::unique_lock<std::shared_mutex> lk(m);
    return cfg;
}

void update_config(const Config& c) {
    std::unique_lock<std::shared_mutex> lk(m);
    cfg = c;
}""",
"Readers take the exclusive lock and still queue",
["shared_mutex only helps with more than 16 readers","Returning cfg copies it outside the lock, racing","update_config() should take a std::shared_lock"],
"std::unique_lock locks a std::shared_mutex in exclusive mode, so every reader excludes every other reader, exactly as with a plain std::mutex. The code is correct, just no faster: the return value is copied from cfg while lk is still held, so there is no data race. Readers should take std::shared_lock<std::shared_mutex>, which lets any number of them hold the mutex together, while update_config() keeps the exclusive lock; giving the writer a shared lock would make its write a data race.",
("out", r"""#include <iostream>
#include <mutex>
#include <shared_mutex>
#include <thread>
std::shared_mutex m;
bool second_reader_can_enter(){ bool got = false; std::thread t([&]{ got = m.try_lock_shared(); if (got) m.unlock_shared(); }); t.join(); return got; }
int main(){
    { std::unique_lock<std::shared_mutex> lk(m); std::cout << second_reader_can_enter(); }
    { std::shared_lock<std::shared_mutex> lk(m); std::cout << second_reader_can_enter(); }
}""", "01"))

q("Condition variables","Medium","C++11+","The service has a single consumer, cv is used only for this flag, and the producer always sets ready while holding m before it calls notify_one(). Yet in rare runs the consumer calls process() while ready is still false. What explains this?",
r"""std::unique_lock<std::mutex> lk(m);
if (!ready) {
    cv.wait(lk);
}
process(job);     // assumes ready is true""",
"A spurious wake-up ends wait() with ready false",
["notify_one() can wake the consumer before ready is set","wait() can return without relocking the mutex","The if statement runs without holding the mutex"],
"wait() may return even though no thread has notified the condition variable; the standard allows these spurious wake-ups, so a return from wait() says nothing about ready. With if, the consumer checks the condition once and then trusts the wake-up. The producer's notify comes after ready is set, wait() always relocks the mutex before returning, and the if runs with lk held, so none of those is the problem. Recheck the condition after every wake-up, with while (!ready) cv.wait(lk); or more simply cv.wait(lk, [] { return ready; });, which runs exactly that loop.",
None)

q("Condition variables","Medium","C++11+","Three consumers wait for one batch to be ready. The producer sets ready under the lock and calls notify_all(). Roughly how long until all three have finished processing?",
r"""void consumer() {
    std::unique_lock<std::mutex> lk(m);
    cv.wait(lk, [] { return ready; });
    process_batch();      // about 100 ms, with lk still held
}""",
"About 300 ms: each holds m while it works",
["About 100 ms: notify_all() starts all three at once","Only one finishes; the others need another notify","It deadlocks, because all three need m at once"],
"notify_all() wakes every waiter, but wait() must relock the mutex before it returns, so the consumers leave wait() one at a time, and each keeps m for its 100 ms of work. Their work therefore runs one after another, about 300 ms in all. No second notification is needed: each woken thread finds the predicate true as soon as it gets the mutex, and the mutex passes on as each lock is released, so nothing deadlocks. To let the work overlap, copy what is needed and call lk.unlock() before process_batch().",
[("out", r"""#include <atomic>
#include <chrono>
#include <condition_variable>
#include <iostream>
#include <mutex>
#include <thread>
#include <vector>
std::mutex m; std::condition_variable cv; bool ready = false; int waiting = 0;
std::atomic<int> active{0}, peak{0};
void process_batch(){ int n = ++active; int p = peak; while (n > p && !peak.compare_exchange_weak(p, n)) {}
    std::this_thread::sleep_for(std::chrono::milliseconds(100)); --active; }
void consumer(){ std::unique_lock<std::mutex> lk(m); ++waiting; cv.wait(lk, []{ return ready; }); process_batch(); }
int main(){
    std::vector<std::thread> ts; for (int i = 0; i < 3; ++i) ts.emplace_back(consumer);
    for (;;) { { std::lock_guard<std::mutex> lk(m); if (waiting == 3) break; } std::this_thread::sleep_for(std::chrono::milliseconds(5)); }
    auto t0 = std::chrono::steady_clock::now();
    { std::lock_guard<std::mutex> lk(m); ready = true; }
    cv.notify_all();
    for (auto& t : ts) t.join();
    auto ms = std::chrono::duration_cast<std::chrono::milliseconds>(std::chrono::steady_clock::now() - t0).count();
    std::cout << peak << ' ' << (ms >= 280);
}""", "1 1"),
 ("out", r"""#include <atomic>
#include <chrono>
#include <condition_variable>
#include <iostream>
#include <mutex>
#include <thread>
#include <vector>
std::mutex m; std::condition_variable cv; bool ready = false; int waiting = 0;
void process_batch(){ std::this_thread::sleep_for(std::chrono::milliseconds(100)); }
void consumer(){ std::unique_lock<std::mutex> lk(m); ++waiting; cv.wait(lk, []{ return ready; }); lk.unlock(); process_batch(); }
int main(){
    std::vector<std::thread> ts; for (int i = 0; i < 3; ++i) ts.emplace_back(consumer);
    for (;;) { { std::lock_guard<std::mutex> lk(m); if (waiting == 3) break; } std::this_thread::sleep_for(std::chrono::milliseconds(5)); }
    auto t0 = std::chrono::steady_clock::now();
    { std::lock_guard<std::mutex> lk(m); ready = true; }
    cv.notify_all();
    for (auto& t : ts) t.join();
    auto ms = std::chrono::duration_cast<std::chrono::milliseconds>(std::chrono::steady_clock::now() - t0).count();
    std::cout << (ms < 250);
}""", "1")])

q("AI-assisted coding","Medium","C++11+","A first prompt to an AI coding assistant, \"Implement a basic thread-safe queue in C++ using std::mutex\", produced a queue that only handles the happy path: it shuts down with a sentinel value and was tested with one consumer. Which next step is most likely to lead to a production-ready queue?",
"",
"State shutdown and multi-consumer needs, then review",
["Regenerate until a demo runs cleanly several times","Ask for more comments, so the code is easier to trust","Ask it to replace the mutex with std::atomic"],
"An assistant fills unstated requirements with the simplest assumptions, so a request for a basic queue gets a basic one: a sentinel for shutdown, a wait that ignores closing, and a demo of the normal flow only. Naming the requirements, such as an explicit close(), several consumers, a return value that signals closed-and-empty (for example std::optional in C++17) and size() and empty() that take the lock, gives a far better first draft. That draft still needs the same careful review, because a demo that runs cleanly says nothing about shutdown paths or races, and neither comments nor atomics make concurrent code correct. The assistant provides a starting point; the reasoning about correctness stays with the developer.",
None)
