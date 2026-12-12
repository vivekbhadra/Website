# Practice set: "Multithreading and Concurrency Basics", part 2: promises and futures,
# std::async, data races, mutexes and lock_guard.

q("Promises and futures","Easy","C++11+","A worker thread needs about 200 ms to compute a calibration offset and then calls p.set_value(42). The main thread reaches f.get() after only 10 ms. What happens in the main thread?",
r"""std::promise<int> p;
std::future<int> f = p.get_future();
std::thread worker([&p] {
    std::this_thread::sleep_for(std::chrono::milliseconds(200));
    p.set_value(42);
});
int offset = f.get();
worker.join();""",
"get() blocks until the value is set, then returns 42",
["get() returns 0 at once, because no value is ready yet","get() throws, because the value is not ready yet","get() returns whatever the shared state holds at that moment"],
"A future is the receiving end of a one-shot channel: get() waits until the promise side stores a value or an exception, and then returns it. There is no partial or default result, and calling get() early is not an error, so no polling or extra locking is needed. Here the main thread simply sleeps inside get() for about 190 ms and then receives 42. The worker is still joined afterwards, because std::future does not manage the std::thread.",
("out", r"""#include <chrono>
#include <future>
#include <iostream>
#include <thread>
int main(){ std::promise<int> p; std::future<int> f = p.get_future();
  std::thread worker([&p]{ std::this_thread::sleep_for(std::chrono::milliseconds(200)); p.set_value(42); });
  auto t0 = std::chrono::steady_clock::now(); int offset = f.get();
  auto ms = std::chrono::duration_cast<std::chrono::milliseconds>(std::chrono::steady_clock::now() - t0).count();
  worker.join(); std::cout << offset << ' ' << (ms >= 150); }""", "42 1"))

q("Promises and futures","Medium","C++11+","A sensor worker reports failures through its promise. The sensor is offline, so read_sensor() throws std::runtime_error(\"sensor offline\"). What happens when the main thread calls f.get()?",
r"""void worker(std::promise<double>& p) {
    try {
        p.set_value(read_sensor());
    } catch (...) {
        p.set_exception(std::current_exception());
    }
}

// main thread, after starting worker with std::ref(p):
double t = f.get();""",
"get() rethrows the runtime_error in the main thread",
["get() returns 0.0, the default value for a double","std::terminate is called, as the exception crossed threads","get() blocks forever, because no value was ever set"],
"set_exception() stores the exception in the shared state in place of a value, and that also makes the state ready. get() then rethrows the stored exception in the thread that calls it, so the main thread can catch the runtime_error and read \"sensor offline\" from what(). The worker does not terminate the program, because it caught the exception itself, and get() does not block, because the state is ready. This is how an error crosses from one thread to another: an exception that escaped the worker's function would call std::terminate instead.",
("out", r"""#include <future>
#include <iostream>
#include <stdexcept>
#include <thread>
double read_sensor(){ throw std::runtime_error("sensor offline"); }
void worker(std::promise<double>& p){ try { p.set_value(read_sensor()); } catch (...) { p.set_exception(std::current_exception()); } }
int main(){ std::promise<double> p; std::future<double> f = p.get_future(); std::thread t(worker, std::ref(p));
  try { double v = f.get(); std::cout << v; } catch (const std::runtime_error& e) { std::cout << "caught: " << e.what(); }
  t.join(); }""", "caught: sensor offline"))

q("Promises and futures","Medium","C++11+","A retry loop was refactored to report every reading through the same promise. The first attempt succeeds. What happens on the second iteration?",
r"""void sample(std::promise<int>& p) {
    for (int attempt = 0; attempt < 3; ++attempt) {
        p.set_value(read_adc());
    }
}""",
"The second set_value() throws std::future_error",
["The second value replaces the first in the future","The future queues all three values for get()","The extra calls are ignored without any error"],
"A promise can be satisfied exactly once. The second set_value() finds a value already stored and throws std::future_error with the code std::future_errc::promise_already_satisfied, and if sample() runs as a thread function, that uncaught exception calls std::terminate. A future never holds more than one result, so values are neither replaced nor queued. To hand over a stream of readings, use a thread-safe queue; to report once, set the value once and leave the loop.",
("out", r"""#include <future>
#include <iostream>
int read_adc(){ return 7; }
int main(){ std::promise<int> p; std::future<int> f = p.get_future();
  try { for (int attempt = 0; attempt < 3; ++attempt) p.set_value(read_adc()); }
  catch (const std::future_error& e) { std::cout << (e.code() == std::future_errc::promise_already_satisfied); }
  std::cout << f.get(); }""", "17"))

q("Promises and futures","Hard","C++11+","start_read() returns at once and the caller later calls get() on the returned future. read_sensor() takes about 100 ms. What is wrong with this code?",
r"""std::future<int> start_read() {
    std::promise<int> p;
    std::future<int> f = p.get_future();
    std::thread([&p] { p.set_value(read_sensor()); }).detach();
    return f;
}""",
"p dies on return, while the worker still uses it",
["Nothing: the returned future keeps the promise alive","detach() copies the lambda's captures, so p stays valid","The future must be returned by reference, not by value"],
"The future shares the result's state with the promise, but it does not own the promise object, which is a local of start_read() and is destroyed when the function returns. Destroying a promise that has not been satisfied stores a std::future_error with the code broken_promise, so the caller's get() throws instead of returning a reading. Later the detached worker calls set_value() on the destroyed promise through a dangling reference, which is undefined behaviour. Capturing by reference copies only the reference, whatever detach() does. The fix is to move the promise into the thread, for example std::thread(worker_fn, std::move(p)) with a std::promise<int> parameter, so the worker owns it.",
("out", r"""#include <chrono>
#include <future>
#include <iostream>
#include <cstdlib>
#include <thread>
int read_sensor(){ std::this_thread::sleep_for(std::chrono::milliseconds(500)); return 5; }
std::future<int> start_read(){ std::promise<int> p; std::future<int> f = p.get_future();
  std::thread([&p]{ p.set_value(read_sensor()); }).detach(); return f; }
int main(){ std::future<int> f = start_read();
  try { std::cout << f.get(); } catch (const std::future_error& e) { std::cout << (e.code() == std::future_errc::broken_promise); }
  std::cout << std::flush; std::_Exit(0); }""", "1"))

q("Promises and futures","Medium","C++11+","This does not compile. The error points at the lambda's capture list and mentions a deleted copy constructor. What is the cause?",
r"""std::promise<int> p;
std::future<int> f = p.get_future();
std::thread consumer([f]() mutable {
    std::cout << f.get() << '\n';
});""",
"std::future is move-only, so [f] cannot copy it",
["A future can only be used by the thread that created it","The lambda must not be mutable when it calls get()","std::thread cannot run a lambda that has captures"],
"std::future has a deleted copy constructor, because exactly one future may receive the result, so [f] tries to copy something that cannot be copied. A future can be moved to another thread and used there, and mutable is correct here, because get() is not a const member function. Move it in instead, with an init-capture [f = std::move(f)]() mutable in C++14, or pass it as a thread argument with std::thread(fn, std::move(f)) in C++11.",
[("fail", r"""#include <future>
#include <iostream>
#include <thread>
int main(){ std::promise<int> p; std::future<int> f = p.get_future();
  std::thread consumer([f]() mutable { std::cout << f.get() << '\n'; }); p.set_value(1); consumer.join(); }""", None),
 ("out", r"""#include <future>
#include <iostream>
#include <thread>
void consume(std::future<int> f){ std::cout << f.get(); }
int main(){ std::promise<int> p; std::future<int> f = p.get_future();
  std::thread consumer(consume, std::move(f)); p.set_value(1); consumer.join(); std::cout << f.valid(); }""", "10")])

q("Promises and futures","Medium","C++11+","A developer adds a log line that reads the result before the existing code uses it. Assume a value has been set. What happens at the second get()?",
r"""std::future<Config> f = load_config_async();
log_info("loaded " + f.get().name);   // new line
Config cfg = f.get();                 // existing line""",
"It fails: the first get() released the shared state",
["It returns the same Config again, since it is cached","It blocks until a second value is produced","It returns a default-constructed Config"],
"get() on a std::future moves the result out and releases the shared state, so afterwards f.valid() is false. Calling get() again breaks its precondition; the standard encourages implementations to throw std::future_error with the code no_state, and libstdc++ does. A future is a one-shot receiver, not a stored value you can read repeatedly. Call get() once and keep the result in a variable, or use std::shared_future (from f.share()), whose get() can be called many times.",
("out", r"""#include <future>
#include <iostream>
#include <string>
struct Config { std::string name; };
int main(){ std::promise<Config> p; std::future<Config> f = p.get_future(); p.set_value(Config{"prod"});
  std::cout << f.get().name << f.valid();
  try { Config c = f.get(); std::cout << c.name; } catch (const std::future_error& e) { std::cout << (e.code() == std::future_errc::no_state); } }""", "prod01"))

q("std::async","Easy","C++11+","When does build_index() run?",
r"""auto f = std::async(std::launch::deferred, build_index);
prepare_ui();
auto index = f.get();""",
"During f.get(), on the thread that calls get()",
["At once, on a new thread, while prepare_ui() runs","At once, on this thread, before async() returns","On a new thread, after prepare_ui() returns"],
"std::launch::deferred does not start anything: it stores the function and its arguments, and runs the function synchronously in the thread that first calls get() or wait() on the future. So prepare_ui() finishes first, and build_index() then runs inside f.get() on the same thread. Deferred execution is lazy evaluation, not concurrency. Use std::launch::async when the work must overlap with prepare_ui().",
("out", r"""#include <future>
#include <iostream>
#include <thread>
std::thread::id ran_on;
int build_index(){ ran_on = std::this_thread::get_id(); std::cout << "index "; return 3; }
int main(){ auto f = std::async(std::launch::deferred, build_index); std::cout << "ui "; int i = f.get();
  std::cout << i << ' ' << (ran_on == std::this_thread::get_id()); }""", "ui index 3 1"))

q("std::async","Medium","C++11+","A service uses std::async(compute_report, day) with no launch policy and relies on the report being computed while the request thread does other work. What does the C++ standard guarantee about where compute_report runs?",
"",
"No overlap is guaranteed: it may be deferred",
["It always runs on a new thread, like std::launch::async","It always runs deferred, like std::launch::deferred","It runs on a pool thread once a core is free"],
"With no policy, std::async uses std::launch::async | std::launch::deferred, which lets the implementation choose either. If it chooses deferred, compute_report runs only when get() or wait() is called, on the calling thread, so nothing overlaps. libstdc++ usually starts a new thread in this case, but that is implementation behaviour, not a guarantee, and other libraries or conditions may differ. When concurrency is the point, pass std::launch::async explicitly.",
None)

q("std::async","Medium","C++11+","On shutdown the function returns early, so f.get() is never reached. Is flush_logs() ever called on that path?",
r"""void shutdown(bool fast) {
    auto f = std::async(std::launch::deferred, flush_logs);
    if (fast) {
        return;
    }
    f.get();
}""",
"No: it runs only if get() or wait() is called",
["Yes: the future's destructor runs it before returning","Yes: it runs on a background thread at program exit","Yes, at some point chosen by the implementation"],
"A deferred task is only a stored call. It runs synchronously when get() or wait() is first called on its future, and if neither ever happens, it never runs at all. Destroying the future of a deferred task does not run or wait for it; only a future from std::launch::async waits in its destructor. If the logs must always be flushed, call flush_logs() directly, or call f.get() on every path.",
("out", r"""#include <future>
#include <iostream>
int flushed = 0;
void flush_logs(){ ++flushed; }
void shutdown(bool fast){ auto f = std::async(std::launch::deferred, flush_logs); if (fast) { return; } f.get(); }
int main(){ shutdown(true); std::cout << flushed; shutdown(false); std::cout << flushed; }""", "01"))

q("std::async","Hard","C++11+","Each upload takes about 2 seconds. With 10 files the loop takes about 20 seconds instead of about 2. Why do the uploads not overlap?",
r"""for (const auto& file : files) {
    std::async(std::launch::async, upload, file);
}""",
"Each temporary future waits for its upload",
["std::async runs all its tasks on one shared thread","launch::async is ignored when called inside a loop","upload() is deferred until the loop ends"],
"The returned std::future is a temporary that is destroyed at the end of each statement. A future that came from std::async with std::launch::async blocks in its destructor until the task has finished, so each iteration starts an upload and then waits for it, and the uploads run one after another. The policy is not ignored: every upload runs asynchronously, as if on a new thread, just never at the same time as another. Keep the futures, for example in a std::vector<std::future<void>>, and wait on them after the loop. This blocking destructor is specific to futures from std::async; a future from a std::promise does not wait.",
("out", r"""#include <atomic>
#include <chrono>
#include <future>
#include <iostream>
#include <thread>
#include <vector>
std::atomic<int> active{0}, peak{0};
void upload(int){ int n = ++active; int p = peak; while (n > p && !peak.compare_exchange_weak(p, n)) {}
  std::this_thread::sleep_for(std::chrono::milliseconds(50)); --active; }
int main(){ std::vector<int> files{1,2,3,4};
  for (const auto& file : files) { std::async(std::launch::async, upload, file); }
  std::cout << peak;
  std::vector<std::future<void>> fs; for (const auto& file : files) fs.push_back(std::async(std::launch::async, upload, file));
  for (auto& f : fs) f.wait(); std::cout << (peak > 1); }""", "11"))

q("std::async","Hard","C++11+","parse_config() throws std::runtime_error because the file is missing. The code below waits for the task but never calls get(). What happens?",
r"""auto f = std::async(std::launch::async, parse_config, path);
f.wait();
std::cout << "config ready\n";
// f is destroyed at the end of the scope""",
"It prints \"config ready\"; the error is lost",
["wait() rethrows the runtime_error in this thread","std::terminate is called in the worker thread","The future's destructor rethrows the error"],
"std::async catches an exception that escapes the task and stores it in the shared state, just as set_exception() would. Only get() rethrows a stored exception; wait() just blocks until the state is ready and returns normally, and the destructor discards the state without throwing. So the program continues as if the configuration loaded, which is a silent failure. Always call get() on futures whose tasks can fail, even when the result type is void.",
("out", r"""#include <future>
#include <iostream>
#include <stdexcept>
#include <string>
int parse_config(const std::string&){ throw std::runtime_error("missing"); }
int main(){ std::string path = "app.cfg";
  { auto f = std::async(std::launch::async, parse_config, path); f.wait(); std::cout << "config ready\n"; }
  auto g = std::async(std::launch::async, parse_config, path);
  try { g.get(); } catch (const std::runtime_error& e) { std::cout << e.what(); } }""", "config ready\nmissing"))

q("Data races","Easy","C++11+","Two threads each call on_request() 100000 times on a shared int, and the total often comes out below 200000. What is the underlying reason?",
r"""int requests = 0;   // shared

void on_request() {
    ++requests;
}""",
"++requests is a load, add and store that can interleave",
["++requests is one instruction, so it is safe","The second thread's writes are kept in its own copy of requests","The threads take turns, so the second loop overwrites the first"],
"Incrementing a shared variable reads its value, adds one and writes the result back. If both threads read the same value before either writes, both store that value plus one, and one increment is lost. Even a single increment instruction is not atomic across cores unless it is a special atomic form, and in C++ terms the unsynchronised access is a data race. There is only one requests variable; neither thread has a private copy. Protect it with a std::mutex or make it a std::atomic<int>.",
("tsan", r"""#include <atomic>
#include <thread>
int requests = 0;
std::atomic<int> ready{0};
__attribute__((noinline)) void on_request(){ ++requests; }
void loop(){ ++ready; while (ready < 2) {} for (int i = 0; i < 100000; ++i) on_request(); }
int main(){ std::thread a(loop), b(loop); a.join(); b.join(); return requests == 0; }""", None))

q("Data races","Medium","C++11+","A shared counter is incremented by two threads with no synchronisation. The test prints the expected total of 2000 in ten consecutive runs on a developer's laptop. What do those ten runs show?",
r"""int hits = 0;
std::thread a([] { for (int i = 0; i < 1000; ++i) ++hits; });
std::thread b([] { for (int i = 0; i < 1000; ++i) ++hits; });
a.join();
b.join();
std::cout << hits << '\n';""",
"Nothing: the code still has a data race",
["The code is correct on this processor","The compiler made the increments atomic","Short loops are too fast to be interrupted"],
"With only 1000 increments, each thread often finishes before the other has even started, so the dangerous interleaving rarely happens, but it is still possible. The unsynchronised accesses are a data race whatever the output, and a different machine, a heavier load or a larger count can produce lost updates. Correct output in testing never proves that concurrent code is free of races. Make hits a std::atomic<int> or protect it with a mutex, and use ThreadSanitizer (-fsanitize=thread), which reports the race even when the output is right.",
("tsan", r"""#include <iostream>
#include <thread>
int hits = 0;
__attribute__((noinline)) void inc(){ ++hits; }
int main(){ std::thread a([]{ for (int i = 0; i < 1000; ++i) inc(); }); std::thread b([]{ for (int i = 0; i < 1000; ++i) inc(); });
  a.join(); b.join(); std::cout << hits << '\n'; }""", None))

q("Data races","Medium","C++11+","A developer chasing lost updates adds a log line inside the loop, and the final count becomes correct in every run. What is the most likely explanation?",
r"""void worker() {
    for (int i = 0; i < 100000; ++i) {
        ++counter;                       // shared int
        std::cout << "tick " << i << '\n';   // added for debugging
    }
}""",
"The print changes timing, so the race rarely shows",
["Printing flushes the CPU caches, which fixes the race","std::cout makes the surrounding statements atomic","The compiler stops optimising code that prints"],
"Printing is slow compared with an increment, so each thread spends almost all of its time in the output code and the two increments seldom overlap. The race on counter is still there: nothing orders the two threads' accesses to it, so the program still has undefined behaviour, and removing the print brings the symptom back. Bugs that disappear when you observe them are typical of races. Fix the access itself with a mutex or std::atomic, and confirm with ThreadSanitizer.",
("tsan", r"""#include <iostream>
#include <thread>
int counter = 0;
void worker(){ for (int i = 0; i < 2000; ++i) { ++counter; std::cout << "tick " << i << '\n'; } }
int main(){ std::thread a(worker), b(worker); a.join(); b.join(); return counter == 0; }""", None))

q("Data races","Hard","C++11+","One thread appends samples while a monitoring thread shows the newest one, with no lock on either side. The monitor sometimes shows garbage, and once the service crashed inside back(). The team argues that only two writers can race. What is the real problem?",
r"""std::vector<double> samples;   // shared

// writer thread
samples.push_back(read_adc());

// monitor thread
if (!samples.empty())
    show(samples.back());""",
"A read at the same time as a write is a data race too",
["std::vector supports one writer plus one reader","Only empty() races; back() alone would be safe","Double reads are atomic, so only stale values occur"],
"A data race needs only two unsynchronised accesses to the same memory where at least one is a write, so a reader racing a writer is undefined behaviour just as two writers are. Here the damage is concrete: push_back() may allocate a larger buffer, move the elements and free the old one while the monitor is reading the size or the old buffer, so it can read freed memory or crash. Standard containers guarantee only that concurrent const operations are safe; a call that changes the container itself, such as push_back(), needs exclusive access. Protect both sides with the same mutex, or pass the samples to the monitor through a thread-safe queue.",
("tsan", r"""#include <thread>
#include <vector>
std::vector<double> samples;
volatile double shown = 0;
int main(){
    std::thread w([]{ for (int i = 0; i < 20000; ++i) samples.push_back(i); });
    std::thread m([]{ for (int i = 0; i < 20000; ++i) if (!samples.empty()) shown = samples.back(); });
    w.join(); m.join();
}""", None))

q("Data races","Medium","C++11+","A lookup table is filled in main() before the worker threads are started, and from then on the workers only read it. A reviewer asks for a mutex around every lookup. Is one needed?",
r"""std::map<std::string, int> codes;   // filled before the threads start

int lookup(const std::string& k) {  // called by 8 worker threads
    return codes.at(k);
}""",
"No: concurrent reads alone are not a data race",
["Yes: any two threads touching one object race","Yes: a map lookup rebalances the tree as it reads","No, but only if codes is declared volatile"],
"A data race needs at least one write, so many threads may read the same object at once, and the standard library treats lookups such as at() and find() as const for data-race purposes, so they can be called concurrently. The writes in main() all happen before the std::thread objects are constructed, and starting a thread makes everything written before it visible to the new thread. Lookups do not rebalance a std::map, and volatile plays no part in thread safety. The reviewer would be right if any thread could still modify codes; note that codes[k] counts as a write, because operator[] inserts a missing key.",
[("tsanok", r"""#include <map>
#include <string>
#include <thread>
#include <vector>
std::map<std::string, int> codes;
int lookup(const std::string& k){ return codes.at(k); }
int main(){
    for (int i = 0; i < 100; ++i) codes["k" + std::to_string(i)] = i;
    std::vector<std::thread> ts;
    for (int t = 0; t < 4; ++t) ts.emplace_back([]{ long sum = 0; for (int i = 0; i < 2000; ++i) sum += lookup("k" + std::to_string(i % 100)); if (sum != 99000) __builtin_abort(); });
    for (auto& t : ts) t.join();
}""", None),
 ("tsan", r"""#include <map>
#include <string>
#include <thread>
std::map<std::string, int> codes;
volatile int sink = 0;
int main(){
    std::thread a([]{ for (int i = 0; i < 500; ++i) sink = codes["a" + std::to_string(i)]; });
    std::thread b([]{ for (int i = 0; i < 500; ++i) sink = codes["b" + std::to_string(i)]; });
    a.join(); b.join();
}""", None)])

q("Mutexes and lock_guard","Easy","C++11+","Two threads call add_reading() concurrently, and readings still gets corrupted. What is wrong?",
r"""std::vector<int> readings;   // shared

void add_reading(int v) {
    std::mutex m;
    std::lock_guard<std::mutex> lock(m);
    readings.push_back(v);
}""",
"Each call creates and locks a different mutex",
["lock_guard must be replaced with std::unique_lock","push_back() is unsafe from two threads even under a lock","push_back() needs a std::recursive_mutex"],
"Mutual exclusion only works when every thread locks the same mutex object. Here m is a local, so each call creates and locks a fresh mutex that no other thread ever sees, and both threads enter the critical section at once. lock_guard is the right tool for this, push_back() is safe under a lock that every thread shares, and nothing here locks recursively; only the mutex's lifetime is wrong. Declare the mutex next to the data it protects, for example as a global or as a member alongside readings.",
("tsan", r"""#include <mutex>
#include <thread>
#include <vector>
std::vector<int> readings;
void add_reading(int v){ std::mutex m; std::lock_guard<std::mutex> lock(m); readings.push_back(v); }
void loop(){ for (int i = 0; i < 1000; ++i) add_reading(i); }
int main(){ std::thread a(loop), b(loop); a.join(); b.join(); }""", None))

q("Mutexes and lock_guard","Medium","C++11+","After the first negative value arrives, every thread that calls record() hangs for ever. Why?",
r"""std::mutex m;
std::vector<int> log_data;

void record(int v) {
    m.lock();
    if (v < 0) {
        return;   // ignore invalid values
    }
    log_data.push_back(v);
    m.unlock();
}""",
"The early return skips unlock(), so m stays locked",
["std::mutex cannot be locked again after a return","A negative value makes push_back() throw and hang","The mutex unlocks itself, but only on the next call"],
"A std::mutex stays locked until unlock() is called, and the early return skips that call, so the next lock() by any thread blocks for ever (locking it again in the same thread is undefined behaviour). An exception thrown by push_back() would leak the lock in the same way. Use std::lock_guard<std::mutex> lock(m); instead: its destructor unlocks the mutex on every path out of the function, including returns and exceptions.",
("out", r"""#include <cstdlib>
#include <iostream>
#include <mutex>
#include <thread>
#include <vector>
std::mutex m; std::vector<int> log_data;
void record(int v){ m.lock(); if (v < 0) { return; } log_data.push_back(v); m.unlock(); }
int main(){ record(5); bool a = false, b = true;
  std::thread t1([&]{ a = m.try_lock(); if (a) m.unlock(); }); t1.join();
  record(-1);
  std::thread t2([&]{ b = m.try_lock(); if (b) m.unlock(); }); t2.join();
  std::cout << a << b << std::flush; std::_Exit(0); }""", "10"))

q("Mutexes and lock_guard","Medium","C++11+","A cache handler takes the lock for the whole request. slow_db_query() takes about 50 ms and does not touch the cache. With 8 worker threads, throughput is no better than with 1. What is the main cause?",
r"""void handle(const Request& r) {
    std::lock_guard<std::mutex> lock(cache_mutex);
    Result res = slow_db_query(r);
    cache[r.key] = res;
}""",
"The query runs under the lock, one request at a time",
["Locking a std::mutex costs more than the query itself","lock_guard is slower than locking the mutex by hand","Threads that use a mutex all share one CPU core"],
"A critical section runs in only one thread at a time, so making the 50 ms query part of it serialises all eight workers on cache_mutex. The cost of locking an uncontended mutex is tiny compared with 50 ms, and lock_guard adds no overhead over manual locking. Keep critical sections short: run slow_db_query() before taking the lock, and hold the lock only for the cache update.",
("out", r"""#include <atomic>
#include <chrono>
#include <iostream>
#include <map>
#include <mutex>
#include <thread>
#include <vector>
std::mutex cache_mutex; std::map<int,int> cache; std::atomic<int> active{0}, peak{0};
int slow_db_query(int k){ int n = ++active; int p = peak; while (n > p && !peak.compare_exchange_weak(p, n)) {}
  std::this_thread::sleep_for(std::chrono::milliseconds(30)); --active; return k; }
void handle(int k){ std::lock_guard<std::mutex> lock(cache_mutex); int res = slow_db_query(k); cache[k] = res; }
int main(){ std::vector<std::thread> ts; for (int i = 0; i < 4; ++i) ts.emplace_back(handle, i); for (auto& t : ts) t.join(); std::cout << peak; }""", "1"))

q("Mutexes and lock_guard","Hard","C++11+","A pricing service updates a quote under a mutex. A reviewer approves get_quote() without a lock, arguing that aligned 8-byte loads are atomic on x86-64. Which statement is correct?",
r"""std::mutex m;
double bid = 0, ask = 0;

void set_quote(double b, double a) {
    std::lock_guard<std::mutex> lock(m);
    bid = b;
    ask = a;
}

std::pair<double, double> get_quote() {
    return {bid, ask};   // no lock
}""",
"A data race: a reader can see a new bid with an old ask",
["It is safe on x86-64, since aligned double loads are atomic","It is safe, because only one thread writes","It is safe, because the writer holds the lock while writing"],
"A lock only protects data when every access, reads included, takes the same mutex. Here get_quote() reads bid and ask while set_quote() may be writing them, which is a data race and therefore undefined behaviour in C++, whatever the hardware does with single loads; a single writer does not help, because the race is between the writer and the readers. Even if each load were atomic, the reader could still take bid from the new quote and ask from the old one, a pair that never existed. Lock m in get_quote() as well, so the two fields are always read together.",
("tsan", r"""#include <mutex>
#include <thread>
#include <utility>
std::mutex m; double bid = 0, ask = 0;
void set_quote(double b, double a){ std::lock_guard<std::mutex> lock(m); bid = b; ask = a; }
std::pair<double,double> get_quote(){ return {bid, ask}; }
int main(){ std::thread w([]{ for (int i = 0; i < 1000; ++i) set_quote(i, i + 1); });
  double s = 0; for (int i = 0; i < 1000; ++i) s += get_quote().first; w.join(); return s < 0; }""", None))

q("Mutexes and lock_guard","Medium","C++11+","Each account has its own mutex. One thread runs transfer(alice, bob, 10) while another runs transfer(bob, alice, 5), and the service occasionally freezes. What is the cause?",
r"""void transfer(Account& from, Account& to, int amount) {
    std::lock_guard<std::mutex> l1(from.m);
    std::lock_guard<std::mutex> l2(to.m);
    from.balance -= amount;
    to.balance += amount;
}""",
"Each thread holds one mutex and waits for the other",
["A thread cannot hold two mutexes at the same time","Nested lock_guard objects release in the wrong order","The two balances need one std::atomic each, not mutexes"],
"The first thread can lock alice.m and the second bob.m; each then waits for the mutex the other holds, and neither can ever continue, which is a deadlock. Holding two mutexes is allowed, and the destructors releasing in reverse order is harmless; the problem is that the two threads acquire the same pair in opposite orders. Always lock in one consistent order (for example by account ID), or acquire both together with std::lock(from.m, to.m) or, from C++17, std::scoped_lock; both avoid this deadlock.",
("out", r"""#include <iostream>
#include <mutex>
#include <thread>
struct Account { std::mutex m; int balance = 1000; };
void transfer(Account& from, Account& to, int amount){ std::lock(from.m, to.m);
  std::lock_guard<std::mutex> l1(from.m, std::adopt_lock); std::lock_guard<std::mutex> l2(to.m, std::adopt_lock);
  from.balance -= amount; to.balance += amount; }
int main(){ Account alice, bob;
  std::thread a([&]{ for (int i = 0; i < 20000; ++i) transfer(alice, bob, 10); });
  std::thread b([&]{ for (int i = 0; i < 20000; ++i) transfer(bob, alice, 10); });
  a.join(); b.join(); std::cout << alice.balance + bob.balance; }""", "2000"))
