# Practice set "Multithreading and Concurrency Basics", part 3:
# std::unique_lock, std::shared_mutex, condition variables, atomics, AI-assisted code review.

# ---------------------------------------------------------------- std::unique_lock

q("std::unique_lock","Easy","C++11+","A worker prepares some data before it touches shared state. At point A, does this thread hold the mutex m?",
r"""std::mutex m;

void update() {
    std::unique_lock<std::mutex> lk(m, std::defer_lock);
    prepare_input();          // point A
    lk.lock();
    apply_to_shared_state();
}""",
"No: the lock is associated with m but not taken yet",
["Yes: unique_lock always locks in its constructor","Yes: defer_lock only defers the unlock to scope end","Only if no other thread was holding m then"],
"std::defer_lock tells the std::unique_lock constructor to associate itself with the mutex without locking it, so the thread does not own m until lk.lock() is called. That is what makes unique_lock more flexible than std::lock_guard, which always locks in its constructor. defer_lock changes when the lock is taken, not when it is released, and whether another thread holds m makes no difference, because no attempt to lock is made at point A. Here, prepare_input() runs without blocking other threads, and lk.owns_lock() reports false until lk.lock() succeeds.",
("out", r"""#include <iostream>
#include <mutex>
#include <thread>
std::mutex m;
int main(){
    std::unique_lock<std::mutex> lk(m, std::defer_lock);
    bool other = false;
    std::thread t([&]{ other = m.try_lock(); if (other) m.unlock(); }); t.join();
    std::cout << lk.owns_lock() << other;
    lk.lock();
    std::cout << lk.owns_lock();
}""", "011"))

q("std::unique_lock","Medium","C++11+","Threads that call record(), which locks m to append to pending, stall for about 50 ms whenever flush() runs. What is the smallest correct fix?",
r"""std::mutex m;
std::vector<Event> pending;   // guarded by m

void flush() {
    std::unique_lock<std::mutex> lk(m);
    std::vector<Event> batch;
    batch.swap(pending);      // take every event, leave pending empty
    write_to_disk(batch);     // slow: about 50 ms
}""",
"Call lk.unlock() after the swap, before write_to_disk()",
["Replace unique_lock with lock_guard, which costs less to hold","Construct lk with std::defer_lock instead","Call lk.unlock() before the swap, so it is not delayed"],
"Only the swap touches shared data; batch is a local vector that no other thread can see, so the slow disk write does not need the lock. Unlocking right after the swap shortens the critical section to a few instructions, and record() no longer waits for the disk. std::lock_guard would hold m for exactly as long, because it cannot be unlocked early. std::defer_lock without a later lock() would leave the swap unprotected, and unlocking before the swap is a data race on pending. The destructor of lk then does nothing, because lk no longer owns m.",
("out", r"""#include <iostream>
#include <mutex>
#include <thread>
#include <vector>
std::mutex m;
std::vector<int> pending{1, 2, 3};
int main(){
    std::unique_lock<std::mutex> lk(m);
    std::vector<int> batch;
    batch.swap(pending);
    lk.unlock();
    std::thread t([]{ std::lock_guard<std::mutex> g(m); pending.push_back(4); });
    t.join();   // would wait forever if m were still held here
    std::cout << batch.size() << pending.size();
}""", "31"))

q("std::unique_lock","Medium","C++11+","A reviewer worries that lk's destructor will unlock m a second time at the closing brace. What actually happens there?",
r"""std::mutex m;
int version = 0;

void publish() {
    std::unique_lock<std::mutex> lk(m);
    ++version;
    lk.unlock();
    notify_listeners();       // runs without the lock
}   // lk is destroyed here""",
"Nothing: lk knows it no longer owns m",
["m is unlocked twice, which is undefined behaviour","The destructor locks m again and then unlocks it","It throws std::system_error"],
"std::unique_lock records whether it currently owns the mutex. lk.unlock() releases m and clears that ownership, so the destructor sees that there is nothing to release and leaves m alone. Unlocking a std::mutex that the thread does not hold would indeed be undefined behaviour, which is exactly why the ownership flag exists; you can query it with lk.owns_lock(). The destructor never relocks, and it does not throw. This is what makes early unlocking with unique_lock safe, unlike calling m.unlock() by hand next to a std::lock_guard.",
("out", r"""#include <iostream>
#include <mutex>
#include <thread>
std::mutex m;
int main(){
    {
        std::unique_lock<std::mutex> lk(m);
        lk.unlock();
        m.lock();      // this thread now holds m directly, not through lk
    }                  // lk is destroyed: if it unlocked m, m would be free now
    bool got = true;
    std::thread t([&]{ got = m.try_lock(); if (got) m.unlock(); }); t.join();
    std::cout << got;
    m.unlock();
}""", "0"))

q("std::unique_lock","Medium","C++11+","This consumer does not compile. What is the reason?",
r"""std::mutex m;
std::condition_variable cv;
bool ready = false;

void consume() {
    std::lock_guard<std::mutex> lk(m);
    cv.wait(lk, [] { return ready; });
    process();
}""",
"wait() requires std::unique_lock, not lock_guard",
["The predicate must be a named function","ready must be std::atomic<bool> for wait() to read it","wait() takes the mutex itself: cv.wait(m, predicate)"],
"std::condition_variable::wait() takes a std::unique_lock<std::mutex>&, because it must release the mutex while the thread sleeps and lock it again before returning. std::lock_guard has no unlock() or lock() member, so it cannot be passed. Any callable that returns bool works as the predicate, and the predicate runs with the mutex held, so a plain bool guarded by m is correct. std::condition_variable::wait() does not accept a bare mutex (std::condition_variable_any does, but cv is not one). Declare std::unique_lock<std::mutex> lk(m); and the code compiles.",
[("fail", r"""#include <condition_variable>
#include <mutex>
std::mutex m; std::condition_variable cv; bool ready = true;
int main(){ std::lock_guard<std::mutex> lk(m); cv.wait(lk, []{ return ready; }); }""", None),
 ("fail", r"""#include <condition_variable>
#include <mutex>
std::mutex m; std::condition_variable cv; bool ready = true;
int main(){ cv.wait(m, []{ return ready; }); }""", None),
 ("out", r"""#include <condition_variable>
#include <iostream>
#include <mutex>
std::mutex m; std::condition_variable cv; bool ready = true;
int main(){ std::unique_lock<std::mutex> lk(m); cv.wait(lk, []{ return ready; }); std::cout << "ok"; }""", "ok")])

# ---------------------------------------------------------------- std::shared_mutex

q("std::shared_mutex","Easy","C++17+","A routing table is read by 16 request threads and replaced about once an hour. It is protected by a std::shared_mutex: readers use std::shared_lock and the updater uses std::unique_lock. Which statement is true?",
"",
"Many readers at once, but the updater only alone",
["Readers and the updater can all hold it at the same time","Only one reader at a time, but readers never block the updater","Exactly one thread of any kind"],
"A std::shared_mutex has two modes. Any number of threads can hold it in shared mode at the same time, which is what std::shared_lock takes, so the 16 readers do not block one another. std::unique_lock takes it in exclusive mode: the updater waits until every shared lock is released, and while it holds the lock no reader or other writer can enter. This is why the type suits data that is read often and changed rarely.",
("out", r"""#include <iostream>
#include <shared_mutex>
#include <thread>
std::shared_mutex m;
int main(){
    std::shared_lock<std::shared_mutex> reader(m);
    bool second_reader = false, writer = true;
    std::thread t([&]{
        second_reader = m.try_lock_shared(); if (second_reader) m.unlock_shared();
        writer = m.try_lock(); if (writer) m.unlock();
    });
    t.join();
    std::cout << second_reader << writer;
}""", "10"))

q("std::shared_mutex","Hard","C++17+","Many threads call record() on every page view. Under load, the map is occasionally corrupted and the service crashes. What is the cause?",
r"""std::shared_mutex m;
std::map<std::string, int> hits;

void record(const std::string& page) {
    std::shared_lock<std::shared_mutex> lk(m);
    ++hits[page];
}""",
"Shared locks let several threads modify the map at once",
["std::map cannot be protected by a std::shared_mutex","The int values need std::atomic<int> as well","shared_lock is released before ++hits[page] finishes"],
"std::shared_lock takes the mutex in shared mode, which is meant for threads that only read, so any number of threads can run record() at the same time. operator[] may insert a new node and ++ writes the value, so concurrent calls are unsynchronised writes to the same map: a data race, which is undefined behaviour and can corrupt the tree. Atomic values would not help, because inserting a key still changes the map's structure. Any code that modifies the data must take the exclusive lock with std::unique_lock<std::shared_mutex>; readers keep using std::shared_lock.",
[("tsan", r"""#include <map>
#include <shared_mutex>
#include <string>
#include <thread>
std::shared_mutex m; std::map<std::string, int> hits;
void record(const std::string& p){ std::shared_lock<std::shared_mutex> lk(m); ++hits[p]; }
int main(){
    std::thread a([]{ for (int i = 0; i < 1000; ++i) record("home"); });
    std::thread b([]{ for (int i = 0; i < 1000; ++i) record("home"); });
    a.join(); b.join();
}""", None),
 ("out", r"""#include <iostream>
#include <map>
#include <mutex>
#include <shared_mutex>
#include <string>
#include <thread>
std::shared_mutex m; std::map<std::string, int> hits;
void record(const std::string& p){ std::unique_lock<std::shared_mutex> lk(m); ++hits[p]; }
int main(){
    std::thread a([]{ for (int i = 0; i < 1000; ++i) record("home"); });
    std::thread b([]{ for (int i = 0; i < 1000; ++i) record("home"); });
    a.join(); b.join();
    std::cout << hits["home"];
}""", "2000")])

q("std::shared_mutex","Medium","C++17+","A team wants to replace std::mutex with std::shared_mutex in one place to improve throughput. In which of these is the change most likely to help?",
"",
"A price table read on every request, changed a few times a day",
["A job queue where every worker thread both pushes and pops items","A request counter that every incoming request increments by one","A log buffer that every thread appends its messages to"],
"std::shared_mutex helps only when most accesses are reads, because only readers can share the lock. In the job queue, the counter and the log buffer, every access modifies the data, so every thread still needs the exclusive lock and they are serialised just as with std::mutex. A shared_mutex also does more bookkeeping than a plain mutex, so in write-heavy code or with very short critical sections it can even be slower. The read-mostly price table is the case it was designed for: many requests read concurrently, and the rare update briefly takes the exclusive lock.",
None)

# ---------------------------------------------------------------- Condition variables

q("Condition variables","Easy","C++11+","A consumer waits for jobs with this loop. The queue is often empty for hours, and the process uses a full CPU core the whole time. What does replacing the loop with a std::condition_variable wait change?",
r"""for (;;) {
    std::lock_guard<std::mutex> lk(m);
    if (!jobs.empty()) {
        run(take(jobs));
    }
}""",
"The consumer sleeps, using no CPU, until it is notified",
["It makes each lock of m cheaper","It lets the consumer check jobs without locking m","It makes the consumer run the instant a job is pushed"],
"The loop is busy-waiting: it locks, checks and unlocks the mutex as fast as it can, which burns a core and also competes with the producer for m. A mutex only gives mutual exclusion; it has no way to tell a thread that something changed. With a condition variable, the consumer blocks inside wait() and the operating system does not schedule it until a producer calls notify_one() or notify_all(), apart from occasional spurious wake-ups, which the predicate handles. Shared data is still read under the mutex, and the woken thread still runs only when the scheduler gives it a turn, so it is not instant.",
None)

q("Condition variables","Medium","C++11+","A reviewer says the producer can never lock m, because the consumer holds m while it waits. Is the reviewer right?",
r"""// consumer thread
std::unique_lock<std::mutex> lk(m);
cv.wait(lk, [] { return ready; });
use(data);

// producer thread
{
    std::lock_guard<std::mutex> lk(m);
    data = build();
    ready = true;
}
cv.notify_one();""",
"No: wait() unlocks m while blocked and relocks it after",
["Yes: this deadlocks unless the producer uses try_lock()","No: unique_lock lets two threads hold m","No: wait() releases m for good, so use(data) runs unlocked"],
"cv.wait(lk, pred) checks the predicate with m held, and if it is false it atomically releases m and blocks the thread. That is what lets the producer lock m, update data and set ready. When the consumer is woken, wait() locks m again before it rechecks the predicate and returns, so use(data) runs with the mutex held. A std::unique_lock is still exclusive: only one thread owns m at a time.",
("out", r"""#include <chrono>
#include <condition_variable>
#include <iostream>
#include <mutex>
#include <thread>
std::mutex m; std::condition_variable cv; bool ready = false; int data = 0;
int main(){
    std::thread c([]{
        std::unique_lock<std::mutex> lk(m);
        cv.wait(lk, []{ return ready; });
        std::cout << "consumer got " << data << " owns=" << lk.owns_lock() << "\n";
    });
    std::this_thread::sleep_for(std::chrono::milliseconds(100));
    { std::lock_guard<std::mutex> lk(m); data = 42; ready = true; }   // blocks forever if wait() kept m
    cv.notify_one();
    c.join();
    std::cout << "producer done\n";
}""", "consumer got 42 owns=1\nproducer done\n"))

q("Condition variables","Hard","C++11+","In roughly one test run in a thousand, this consumer hangs forever. The producer always runs. What is the cause?",
r"""void consumer() {
    std::unique_lock<std::mutex> lk(m);
    cv.wait(lk);              // no predicate
    process(data);
}

void producer() {
    {
        std::lock_guard<std::mutex> lk(m);
        data = load();
    }
    cv.notify_one();
}""",
"A notify_one() made before the wait() is simply lost",
["notify_one() is ignored unless it is called while m is held","wait() without a predicate ignores notify_one()","notify_one() may wake some other thread than the consumer"],
"A condition variable has no memory: notify_one() wakes a thread that is already waiting, and if none is waiting the notification does nothing. When the producer happens to run first, the consumer later calls wait() and sleeps forever. Without a predicate, a spurious wake-up could also let the consumer process data that is not ready. The fix is a shared flag set under the mutex and a predicate: cv.wait(lk, [] { return ready; }) checks the flag before sleeping, so it returns at once if the event has already happened. Notifying after the lock is released is fine.",
("out", r"""#include <chrono>
#include <condition_variable>
#include <iostream>
#include <mutex>
std::mutex m; std::condition_variable cv;
int main(){
    cv.notify_one();                    // nobody is waiting yet
    std::unique_lock<std::mutex> lk(m);
    auto r = cv.wait_for(lk, std::chrono::milliseconds(200));
    std::cout << (r == std::cv_status::timeout ? "lost" : "woken");
    bool ready = true;                  // the event was recorded in shared state
    std::cout << ' ' << cv.wait_for(lk, std::chrono::milliseconds(200), [&]{ return ready; });
}""", "lost 1"))

q("Condition variables","Hard","C++11+","The consumer uses a predicate, yet in rare runs it still sleeps forever after the producer has finished. What is wrong?",
r"""std::mutex m;
std::condition_variable cv;
bool ready = false;

void producer() {
    ready = true;             // no lock
    cv.notify_one();
}

void consumer() {
    std::unique_lock<std::mutex> lk(m);
    cv.wait(lk, [] { return ready; });
}""",
"The notify can land after the check but before the sleep",
["wait() checks the predicate without holding m","ready must be std::atomic<bool> for the predicate to see it","The predicate runs only after a notification"],
"The consumer checks ready with m held and, if it is false, goes to sleep; the mutex is what stops the producer from changing ready in between. Because the producer writes ready without m, it can set the flag and notify just after the check but before the consumer is waiting, so the notification is lost. The unlocked write is also a data race. The predicate is always checked with m held, so that is not the gap. Making ready atomic removes the data race but not the missed wake-up. Set ready while holding m, then call notify_one(), before or after releasing the lock.",
("tsan", r"""#include <chrono>
#include <condition_variable>
#include <mutex>
#include <thread>
std::mutex m; std::condition_variable cv; bool ready = false;
int main(){
    std::thread c([]{ std::unique_lock<std::mutex> lk(m); cv.wait_for(lk, std::chrono::seconds(1), []{ return ready; }); });
    std::thread p([]{ ready = true; cv.notify_one(); });
    c.join(); p.join();
}""", None))

q("Condition variables","Medium","C++11+","Four worker threads are blocked in cv.wait(lk, [] { return loaded; }) until the configuration is loaded. The loader sets loaded = true while holding the mutex, then calls cv.notify_one() once. What happens?",
"",
"Only one worker starts; the other three keep sleeping",
["All four start, because they share the same predicate","All four start in turn, each waking the next one","None start: notify_one() needs a single waiter"],
"notify_one() wakes at most one waiting thread. That worker rechecks the predicate, finds loaded true and continues, but the other three stay blocked even though their condition is now true, because nothing wakes them to check it (barring a rare spurious wake-up). A woken thread does not pass the notification on. When one event concerns every waiter, as here, call cv.notify_all(); each thread wakes, reacquires the mutex in turn and checks the predicate itself. notify_one() suits cases where any single waiter can handle the event, such as one new item in a work queue.",
[("out", r"""#include <atomic>
#include <chrono>
#include <condition_variable>
#include <iostream>
#include <mutex>
#include <thread>
#include <vector>
std::mutex m; std::condition_variable cv; bool loaded = false; int waiting = 0; std::atomic<int> fast{0};
void worker(){
    std::unique_lock<std::mutex> lk(m); ++waiting;
    auto t0 = std::chrono::steady_clock::now();
    cv.wait_for(lk, std::chrono::seconds(2), []{ return loaded; });
    if (std::chrono::steady_clock::now() - t0 < std::chrono::seconds(1)) ++fast;
}
int main(){
    std::vector<std::thread> ts; for (int i = 0; i < 4; ++i) ts.emplace_back(worker);
    for (;;) { { std::lock_guard<std::mutex> lk(m); if (waiting == 4) break; } std::this_thread::sleep_for(std::chrono::milliseconds(10)); }
    { std::lock_guard<std::mutex> lk(m); loaded = true; }
    cv.notify_one();
    for (auto& t : ts) t.join();
    std::cout << fast;
}""", "1"),
 ("out", r"""#include <atomic>
#include <chrono>
#include <condition_variable>
#include <iostream>
#include <mutex>
#include <thread>
#include <vector>
std::mutex m; std::condition_variable cv; bool loaded = false; int waiting = 0; std::atomic<int> fast{0};
void worker(){
    std::unique_lock<std::mutex> lk(m); ++waiting;
    auto t0 = std::chrono::steady_clock::now();
    cv.wait_for(lk, std::chrono::seconds(2), []{ return loaded; });
    if (std::chrono::steady_clock::now() - t0 < std::chrono::seconds(1)) ++fast;
}
int main(){
    std::vector<std::thread> ts; for (int i = 0; i < 4; ++i) ts.emplace_back(worker);
    for (;;) { { std::lock_guard<std::mutex> lk(m); if (waiting == 4) break; } std::this_thread::sleep_for(std::chrono::milliseconds(10)); }
    { std::lock_guard<std::mutex> lk(m); loaded = true; }
    cv.notify_all();
    for (auto& t : ts) t.join();
    std::cout << fast;
}""", "4")])

q("Condition variables","Medium","C++11+","In a code review, someone flags that notify_one() is called after the lock has been released. The consumer waits with cv.wait(lk, [] { return ready; }). Is it a bug?",
r"""{
    std::lock_guard<std::mutex> lk(m);
    ready = true;
}
cv.notify_one();""",
"No: ready was set under the lock, so it is safe",
["Yes: a notify after unlocking can be lost","Yes: the waiter may wake and still find ready false","No, but only because writes to a bool are atomic"],
"What matters is that ready is changed while m is held. The waiter checks the predicate under the same mutex, so either it sees ready true and does not sleep, or it is already waiting when notify_one() is called; there is no gap in which the notification can be missed. Once woken, it relocks m and reads the true value. Notifying after unlocking is common and can be slightly more efficient, because the woken thread need not immediately block on a mutex that the notifier still holds. The bool is not what makes this safe: unsynchronised writes to a plain bool are a data race.",
("out", r"""#include <condition_variable>
#include <iostream>
#include <mutex>
#include <thread>
std::mutex m; std::condition_variable cv; bool ready = false;
int main(){
    std::thread c([]{ std::unique_lock<std::mutex> lk(m); cv.wait(lk, []{ return ready; }); std::cout << "woke with ready=" << ready; });
    { std::lock_guard<std::mutex> lk(m); ready = true; }
    cv.notify_one();
    c.join();
}""", "woke with ready=1"))

# ---------------------------------------------------------------- Atomic operations

q("Atomic operations","Easy","C++11+","Eight threads each run this line 1000 times, and then all of them are joined. What value does requests hold?",
r"""std::atomic<int> requests{0};

// in each of the 8 threads, 1000 times:
requests.fetch_add(1);""",
"Exactly 8000",
["Up to 8000","8000 only if a mutex also guards the call","Exactly 1000, since each thread has its own copy"],
"fetch_add() is an atomic read-modify-write: reading the old value, adding 1 and storing the result happen as one indivisible step, so no other thread can slip in between and no increment is lost. All threads share the same std::atomic<int> object, so the 8000 increments all land on it, and join() makes the final value visible to the main thread. No mutex is needed for a single counter like this. ++requests on a std::atomic<int> is equally atomic.",
("out", r"""#include <atomic>
#include <iostream>
#include <thread>
#include <vector>
std::atomic<int> requests{0};
int main(){
    std::vector<std::thread> ts;
    for (int t = 0; t < 8; ++t) ts.emplace_back([]{ for (int i = 0; i < 1000; ++i) requests.fetch_add(1); });
    for (auto& t : ts) t.join();
    std::cout << requests.load();
}""", "8000"))

q("Atomic operations","Medium","C++11+","Load tests show hits ending up lower than the number of requests served, even though it is a std::atomic<int>. Why?",
r"""std::atomic<int> hits{0};

void on_request() {     // called from many threads
    hits = hits + 1;
}""",
"It is an atomic load followed by a separate atomic store",
["Assigning to a std::atomic<int> is not itself an atomic store","The compiler merges increments from different threads","Atomics must be given memory_order_seq_cst explicitly"],
"Each access to hits is atomic, but the expression reads the value in one atomic operation and writes the new value in another. Two threads can both read 41 and both store 42, so one request is lost, exactly as with a plain int, but without undefined behaviour. The store itself is atomic, and the default memory order is already std::memory_order_seq_cst, so neither is the problem. Use ++hits or hits.fetch_add(1), which perform the whole read-modify-write as one indivisible operation.",
None)

q("Atomic operations","Medium","C++11+","In release builds, join() occasionally never returns after main() sets stop. What is the correct diagnosis and fix?",
r"""bool stop = false;

void worker() {
    while (!stop) {
        poll_sensor();
    }
}

// main thread, later:
stop = true;
t.join();""",
"It is a data race; declare stop as std::atomic<bool>",
["Declare stop as volatile, so the loop rereads it each time","Guard only the write in main() with a mutex","Call std::this_thread::yield() in the loop to publish it"],
"One thread writes stop while another reads it without synchronisation, which is a data race and undefined behaviour. In practice, an optimiser that can see poll_sensor() does not change stop may read it once and turn the loop into an endless one. volatile does not make accesses thread-safe in C++, and locking only the writer still leaves the reads unsynchronised; yield() changes scheduling, not visibility. Declare std::atomic<bool> stop{false};: every load then sees a value written by some thread, and the worker leaves the loop once it observes true.",
[("tsan", r"""#include <chrono>
#include <thread>
bool stop = false;
int main(){
    std::thread t([]{ while (!stop) { std::this_thread::yield(); } });
    std::this_thread::sleep_for(std::chrono::milliseconds(50));
    stop = true;
    t.join();
}""", None),
 ("tsan", r"""#include <chrono>
#include <thread>
volatile bool stop = false;
int main(){
    std::thread t([]{ while (!stop) { std::this_thread::yield(); } });
    std::this_thread::sleep_for(std::chrono::milliseconds(50));
    stop = true;
    t.join();
}""", None),
 ("out", r"""#include <atomic>
#include <chrono>
#include <iostream>
#include <thread>
std::atomic<bool> stop{false};
int main(){
    std::thread t([]{ while (!stop) {} });
    std::this_thread::sleep_for(std::chrono::milliseconds(50));
    stop = true;
    t.join();
    std::cout << "stopped";
}""", "stopped")])

q("Atomic operations","Hard","C++11+","On an AArch64 server, the reader thread occasionally uses port 0 instead of 8080. What is wrong?",
r"""struct Config { int port = 0; };
Config cfg;
std::atomic<bool> ready{false};

// writer thread
cfg.port = 8080;
ready.store(true, std::memory_order_relaxed);

// reader thread
while (!ready.load(std::memory_order_relaxed)) {}
connect_to(cfg.port);""",
"relaxed orders nothing: use release and acquire",
["cfg must be std::atomic too, as an atomic orders only itself","The loop needs a short sleep so the CPU cache is flushed","relaxed is fine; the loop is optimised away"],
"std::memory_order_relaxed makes each operation on ready atomic but orders nothing else, so seeing ready == true does not guarantee seeing the earlier write to cfg.port. The program has a data race on cfg.port, and weakly ordered CPUs such as AArch64 really can show the stale value. A release store paired with an acquire load that reads it makes every write before the store visible after the load. Making port a relaxed atomic would remove the undefined behaviour but not the stale read, and sleeping does not create ordering. Relaxed is right for a pure counter, but not for a flag that publishes other data.",
[("tsan", r"""#include <atomic>
#include <thread>
struct Config { int port = 0; };
Config cfg; std::atomic<bool> ready{false};
int main(){
    std::thread w([]{ cfg.port = 8080; ready.store(true, std::memory_order_relaxed); });
    std::thread r([]{ while (!ready.load(std::memory_order_relaxed)) {} volatile int p = cfg.port; (void)p; });
    w.join(); r.join();
}""", None),
 ("out", r"""#include <atomic>
#include <iostream>
#include <thread>
struct Config { int port = 0; };
Config cfg; std::atomic<bool> ready{false}; int seen = 0;
int main(){
    std::thread w([]{ cfg.port = 8080; ready.store(true, std::memory_order_release); });
    std::thread r([]{ while (!ready.load(std::memory_order_acquire)) {} seen = cfg.port; });
    w.join(); r.join();
    std::cout << seen;
}""", "8080")])

q("Atomic operations","Hard","C++11+","Transfers run on several threads while an auditor thread calls total(). The auditor sometimes reports 90 instead of 100. Both balances are std::atomic<int>, so why?",
r"""std::atomic<int> account_a{100};
std::atomic<int> account_b{0};

void transfer(int n) {
    account_a -= n;
    account_b += n;
}

int total() {
    return account_a + account_b;
}""",
"total() can run between the two separate updates",
["-= and += on a std::atomic are not atomic operations","The default memory order is relaxed, so updates are delayed","Atomics allow only one writer thread"],
"account_a -= n and account_b += n are each indivisible read-modify-write operations, so no update is lost. But the invariant that the two balances add up to 100 spans two variables, and nothing stops total() from reading after the first update and before the second, when 10 has left one account and not yet arrived in the other. The default memory order is std::memory_order_seq_cst, and atomics allow any number of writers, so neither is the cause. When several variables must change together, protect all of them, in transfer() and total(), with one mutex.",
None)

# ---------------------------------------------------------------- AI-assisted coding

q("AI-assisted coding","Medium","C++11+","An AI assistant generates a ThreadSafeQueue<T> and a demo in which the producer pushes -1 to tell the consumer to stop. In review, why is this a weak shutdown design for a reusable queue?",
"",
"-1 may be real data, and T need not be a number",
["It is fine for production once -1 is documented as reserved","A sentinel cannot wake a waiting consumer","A sentinel costs a lock, while a closed flag needs none"],
"A sentinel gives one data value a special meaning, so it breaks as soon as -1 is a real reading, and it cannot work at all for a T such as std::string or a struct with no spare value. With several consumers, the producer would also have to push one sentinel per consumer. Pushing a sentinel does wake a waiting consumer, like any push, so that is not the problem, and a closed flag must also be set under the queue's mutex. The cleaner design is an explicit close() that sets a closed flag under the lock and calls notify_all(), with wait_and_pop() reporting closed-and-empty to the caller.",
None)

q("AI-assisted coding","Medium","C++17+","An AI-generated queue gains a close() method. After the producer calls close(), a consumer that is blocked on an empty queue never returns. Why?",
r"""std::optional<T> wait_and_pop() {
    std::unique_lock<std::mutex> lock(m_mutex);
    m_cv.wait(lock, [this] { return !m_queue.empty(); });
    T item = std::move(m_queue.front());
    m_queue.pop();
    return item;
}

void close() {
    {
        std::lock_guard<std::mutex> lock(m_mutex);
        m_closed = true;
    }
    m_cv.notify_all();
}""",
"The predicate ignores m_closed, so it sleeps again",
["close() must call notify_one() once for each waiting consumer","notify_all() runs after unlocking, so the wake-up is lost","m_closed must be std::atomic<bool>"],
"notify_all() does wake the consumer, but wait() returns only when its predicate is true. The predicate checks only !m_queue.empty(), which is still false, so the consumer blocks again and waits forever. The flag is set under m_mutex and the predicate reads it under the same mutex, so it needs no atomic, and notifying after unlocking is fine. Change the predicate to [this] { return !m_queue.empty() || m_closed; }, and return std::nullopt when the queue is closed and empty. A demo that pushes a few items and exits never reaches this path, which is why such a bug survives a happy-path test.",
("out", r"""#include <chrono>
#include <condition_variable>
#include <iostream>
#include <mutex>
#include <queue>
std::mutex m_mutex; std::condition_variable m_cv; std::queue<int> m_queue; bool m_closed = false;
int main(){
    { std::lock_guard<std::mutex> lock(m_mutex); m_closed = true; }
    m_cv.notify_all();
    std::unique_lock<std::mutex> lock(m_mutex);
    bool old_pred = m_cv.wait_for(lock, std::chrono::milliseconds(300), []{ return !m_queue.empty(); });
    bool new_pred = m_cv.wait_for(lock, std::chrono::milliseconds(300), []{ return !m_queue.empty() || m_closed; });
    std::cout << old_pred << new_pred;
}""", "01", "-std=c++17"))

q("AI-assisted coding","Medium","C++17+","The queue's wait predicate now includes m_closed. What should wait_and_pop() do at the marked line, when it wakes to find the queue closed and empty?",
r"""std::optional<T> wait_and_pop() {
    std::unique_lock<std::mutex> lock(m_mutex);
    m_cv.wait(lock, [this] { return !m_queue.empty() || m_closed; });
    if (m_queue.empty()) {
        // closed and empty: what now?
    }
    T item = std::move(m_queue.front());
    m_queue.pop();
    return item;
}""",
"return std::nullopt;",
["return T{};","Wait again until another item arrives","Pop and return m_queue.front() anyway"],
"Returning std::nullopt tells the caller that no more items will ever come, without reserving any value of T, so the consumer can write while (auto item = q.wait_and_pop()) { ... }. T{} would be indistinguishable from a real item, and might not even compile for a type with no default constructor. Waiting again would block forever, because a closed queue receives no more pushes. Calling front() on an empty std::queue is undefined behaviour. Items pushed before close() are still returned first, because the function only reports the end once the queue is both closed and empty.",
("out", r"""#include <condition_variable>
#include <iostream>
#include <mutex>
#include <optional>
#include <queue>
template <typename T> class ThreadSafeQueue {
    std::queue<T> m_queue; std::mutex m_mutex; std::condition_variable m_cv; bool m_closed = false;
public:
    void push(T v){ { std::lock_guard<std::mutex> l(m_mutex); m_queue.push(std::move(v)); } m_cv.notify_one(); }
    void close(){ { std::lock_guard<std::mutex> l(m_mutex); m_closed = true; } m_cv.notify_all(); }
    std::optional<T> wait_and_pop(){
        std::unique_lock<std::mutex> lock(m_mutex);
        m_cv.wait(lock, [this]{ return !m_queue.empty() || m_closed; });
        if (m_queue.empty()) return std::nullopt;
        T item = std::move(m_queue.front()); m_queue.pop(); return item;
    }
};
int main(){
    ThreadSafeQueue<int> q; q.push(1); q.push(2); q.close();
    while (auto item = q.wait_and_pop()) std::cout << *item;
    std::cout << "end";
}""", "12end"))

q("AI-assisted coding","Hard","C++11+","During review of an AI-generated queue, the size() member below fails to compile as soon as the code calls it. Which change keeps size() const and thread-safe?",
r"""template <typename T>
class ThreadSafeQueue {
    std::queue<T> m_queue;
    std::mutex m_mutex;
public:
    std::size_t size() const noexcept {
        std::lock_guard<std::mutex> lock(m_mutex);
        return m_queue.size();
    }
    // push(), wait_and_pop() and close() lock m_mutex
};""",
"Declare the mutex mutable: mutable std::mutex m_mutex;",
["Declare the queue mutable: mutable std::queue<T> m_queue;","Drop the lock, since size() does not change the queue","Lock with std::shared_lock, which works on a const mutex"],
"Inside a const member function m_mutex is const, and std::lock_guard needs to call lock() and unlock() on it, which are non-const operations. Locking does not change the queue's observable state, so declaring the mutex mutable is the standard idiom and lets size() lock the same mutex as push() and pop(). Making the queue mutable leaves the mutex const, so the error remains. Dropping the lock compiles, but reading the queue while another thread pushes is a data race. std::shared_lock needs a mutex with lock_shared(), which std::mutex does not have.",
[("fail", r"""#include <cstddef>
#include <mutex>
#include <queue>
template <typename T> class ThreadSafeQueue { std::queue<T> m_queue; std::mutex m_mutex;
public: std::size_t size() const noexcept { std::lock_guard<std::mutex> lock(m_mutex); return m_queue.size(); } };
int main(){ ThreadSafeQueue<int> q; return static_cast<int>(q.size()); }""", None),
 ("fail", r"""#include <cstddef>
#include <mutex>
#include <queue>
template <typename T> class ThreadSafeQueue { mutable std::queue<T> m_queue; std::mutex m_mutex;
public: std::size_t size() const noexcept { std::lock_guard<std::mutex> lock(m_mutex); return m_queue.size(); } };
int main(){ ThreadSafeQueue<int> q; return static_cast<int>(q.size()); }""", None),
 ("out", r"""#include <cstddef>
#include <iostream>
#include <mutex>
#include <queue>
template <typename T> class ThreadSafeQueue { std::queue<T> m_queue; mutable std::mutex m_mutex;
public:
    void push(T v){ std::lock_guard<std::mutex> lock(m_mutex); m_queue.push(v); }
    std::size_t size() const noexcept { std::lock_guard<std::mutex> lock(m_mutex); return m_queue.size(); } };
int main(){ ThreadSafeQueue<int> q; q.push(1); q.push(2); const auto& c = q; std::cout << c.size(); }""", "2"),
 ("tsan", r"""#include <cstddef>
#include <mutex>
#include <queue>
#include <thread>
template <typename T> class ThreadSafeQueue { std::queue<T> m_queue; std::mutex m_mutex;
public:
    void push(T v){ std::lock_guard<std::mutex> lock(m_mutex); m_queue.push(v); }
    std::size_t size() const noexcept { return m_queue.size(); } };
int main(){
    ThreadSafeQueue<int> q; volatile std::size_t n = 0;
    std::thread p([&]{ for (int i = 0; i < 1000; ++i) q.push(i); });
    std::thread r([&]{ for (int i = 0; i < 1000; ++i) n = q.size(); });
    p.join(); r.join();
}""", None)])

q("AI-assisted coding","Medium","C++11+","Both empty() and pop() lock the queue's mutex internally, and pop() assumes the queue is not empty. With two consumer threads, the service sometimes crashes inside pop(). Why?",
r"""// each consumer thread:
if (!q.empty()) {
    int item = q.pop();
    handle(item);
}""",
"Another consumer can take the item between the calls",
["empty() returns a cached value that needs std::atomic","Locking the same mutex twice in a row is undefined","pop() must call notify_all() for the others"],
"Each call is safe on its own, but the lock is released when empty() returns, so the check and the action are two separate critical sections. Both consumers can see one item, both pass the check, and the second pop() then runs on an empty queue. Locking the mutex again after it has been released is fine, and no caching is involved. The fix is an interface that checks and removes in one locked operation, such as try_pop() returning std::optional<T> or a blocking wait_and_pop(). This is why a thread-safe queue does not offer separate empty() and pop() for consumers to combine.",
None)
