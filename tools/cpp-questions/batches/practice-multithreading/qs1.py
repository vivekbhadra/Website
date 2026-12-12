# Practice set: "Multithreading and Concurrency Basics", part 1: concurrency, processes, thread lifecycle, RAII threads.

q("Concurrency and parallelism","Easy","C++11+","A single-core microcontroller runs a pre-emptive scheduler with three threads: sensor sampling, logging and a display refresh. All three make steady progress. How is this system best described?",
"",
"Concurrent, but not parallel",
["Parallel, but not concurrent","Both concurrent and parallel","Neither: one core runs one task"],
"Concurrency means several tasks make progress in overlapping time, which a single core achieves by giving each thread short time slices and switching between them. Parallelism means instructions from different tasks execute at the same instant, which needs more than one core. With one core only one instruction stream runs at any moment, so the system is concurrent but not parallel. It is not \"neither\": steady progress on all three tasks is exactly what concurrency provides.",
None)

q("Concurrency and parallelism","Easy","C++11+","A single-core board ran one thread that read a sensor and then wrote each reading to slow flash storage, and the sensor readings were late. The flash driver blocks the calling thread until each write completes. Moving the flash writes to a second thread made the readings arrive on time, although the board still has one core. Why did this help?",
"",
"The reader runs while the writer waits for the flash",
["The second thread runs on a hidden extra core","A separate thread makes each flash write complete faster","Both threads now execute instructions at the same instant"],
"A thread that waits for slow I/O does not need the CPU, so the scheduler can give the core to another thread that is ready to run. In the single-threaded version the sensor code sat idle behind every flash write; now it runs during those waits. The flash writes are no faster, and nothing executes in parallel: this is concurrency on one core, and its benefit here is responsiveness rather than raw speed.",
None)

q("Concurrency and parallelism","Medium","C++11+","A CPU-bound calculation takes 8 seconds in one thread on a single-core machine. A developer splits it evenly across 4 threads and runs it on the same machine. What total run time should they expect?",
"",
"About 8 seconds, or slightly more",
["About 2 seconds","About 4 seconds","It cannot run: 4 threads need 4 cores"],
"With one core, only one thread executes at a time, so the four threads simply take turns and the total amount of computation is unchanged. Switching between threads adds a little overhead, so the result is about 8 seconds or slightly worse. A speed-up needs parallel hardware: on a machine with 4 free cores the same split could approach 2 seconds. The machine can run any number of threads on one core; they are interleaved by the scheduler.",
None)

q("Concurrency and parallelism","Medium","C++11+","A design review states: \"Our ingest service is concurrent, so its batch jobs will finish eight times faster on the new 8-core server.\" Which statement best corrects this?",
"",
"Speed-up needs work split across cores, not just concurrency",
["It is right: concurrent code always uses every available core","It is right, but only if every task is I/O-bound","Speed-up comes from switching between tasks faster on one core"],
"Concurrency is a design property: the program is structured as tasks that can make progress independently, which mainly improves responsiveness. Parallelism is an execution property: work actually runs on several cores at once, which improves throughput. A concurrent design can run in parallel when cores are available, but only work that is divided into independent pieces can benefit, and only up to the number of cores. Faster switching on one core never adds throughput.",
None)

q("Processes and threads","Easy","C++11+","A media application loads third-party codecs. One codec occasionally writes through a wild pointer. Why might the team run codecs in a separate process instead of a thread of the application?",
"",
"Its private address space stops it corrupting the app",
["A crash in a thread ends only that thread, not the app","Processes start and communicate faster than threads","Threads cannot write through pointers into shared memory"],
"Each process runs in its own private address space, so a wild write in the codec process can only damage that process, and the application survives if it crashes. Threads of one process share a single address space: a wild write from a codec thread can corrupt any of the application's data, and a fatal signal such as a segmentation fault normally ends the whole process. The price of isolation is cost: processes are heavier to start, and data must be exchanged through IPC such as pipes, sockets or shared memory.",
None)

q("Processes and threads","Medium","C++11+","Two threads run worker() at the same time. Which of these variables refer to the same object in both threads?",
r"""int g_requests = 0;

void worker()
{
    static int s_calls = 0;
    int local_count = 0;
    // ...
}""",
"g_requests and s_calls",
["g_requests only","All three","None: each thread gets its own copy"],
"All threads of a process share one address space, so there is exactly one g_requests and exactly one s_calls (a static local has static storage duration, like a global). Each thread has its own stack, so each call of worker() gets its own local_count. Static locals are a common trap: they look local but are shared, so two threads updating s_calls need synchronisation just like a global.",
("out", r"""#include <atomic>
#include <cstdint>
#include <iostream>
#include <thread>
int g_requests = 0;
std::uintptr_t ga[2], sa[2], la[2];
std::atomic<int> arrived{0};
void worker(int id)
{
    static int s_calls = 0;
    int local_count = 0;
    ga[id] = reinterpret_cast<std::uintptr_t>(&g_requests);
    sa[id] = reinterpret_cast<std::uintptr_t>(&s_calls);
    la[id] = reinterpret_cast<std::uintptr_t>(&local_count);
    ++arrived;
    while (arrived < 2) {}   // keep both stacks alive at the same time
}
int main()
{
    std::thread a(worker, 0), b(worker, 1);
    a.join(); b.join();
    std::cout << (ga[0] == ga[1]) << (sa[0] == sa[1]) << (la[0] == la[1]);
}""", "110"))

q("Processes and threads","Medium","C++11+","In a trading engine, three components read the latest market prices and update shared positions within microseconds of each other. Why does the team run them as threads of one process rather than as three processes?",
"",
"They share one address space, so no data is copied",
["Processes cannot exchange data with each other at all","Threads need no synchronisation for shared data","Separate processes cannot run at the same time"],
"Threads of one process see the same memory, so a price written by one component is directly readable by the others with no copying. Separate processes can exchange data, but only through IPC mechanisms such as pipes, sockets, message queues or explicitly shared memory, which adds cost and complexity to tightly coupled work. The speed comes with a duty: because the data is shared, every access to it must still be synchronised, or the components can act on half-updated prices.",
None)

q("Processes and threads","Easy","C++11+","To avoid the cost of passing messages, a team merges three cooperating processes into one process with three threads that work on the same data structures. What new responsibility do they take on?",
"",
"Synchronising access to the data they now share",
["Copying data between the threads through pipes","Giving each thread its own page tables and handles","None: shared memory keeps itself consistent"],
"As separate processes, each component had private memory and the operating system's IPC mechanisms controlled every exchange. As threads, they read and write the same objects directly, which is fast but means two threads can now modify the same data at the same time. Without synchronisation such as a mutex, that leads to race conditions and corrupted data. Shared memory gives speed, not safety.",
None)

q("Thread lifecycle","Easy","C++11+","When does log_start() begin running?",
r"""std::thread t(log_start);
setup();
t.join();""",
"Once t is constructed, alongside setup()",
["Only when t.join() is called","Only after setup() has returned","When t is destroyed at the end of scope"],
"Constructing a std::thread with a callable launches a new thread of execution, and the callable may start running as soon as the constructor completes, concurrently with the code that created it; exactly when is up to the scheduler. The std::thread object is only a handle: join() does not start the thread, it waits for it to finish. Here log_start() and setup() may run at the same time, in any interleaving the scheduler chooses.",
("out", r"""#include <atomic>
#include <chrono>
#include <iostream>
#include <thread>
std::atomic<bool> started{false};
void log_start() { started = true; }
int main()
{
    std::thread t(log_start);
    for (int i = 0; i < 500 && !started; ++i) std::this_thread::sleep_for(std::chrono::milliseconds(10));
    std::cout << started.load();   // set before join() is ever called
    t.join();
}""", "1"))

q("Thread lifecycle","Easy","C++11+","A test checks the exact text this program prints, and it fails intermittently. What does C++ guarantee about the order of the output?",
r"""void report()
{
    std::cout << "A1\n";
    std::cout << "A2\n";
}

int main()
{
    std::thread t(report);
    std::cout << "M\n";
    t.join();
}""",
"Only that A1 appears before A2",
["M always comes first, since main started first","A1 and A2 come first, since t started first","The order is fixed for a given binary"],
"The two threads run concurrently, and the scheduler decides which one runs when, so the main thread's M can appear before, between or after the worker's lines, and the result can change from run to run. Within one thread, statements run in order, so A1 is written before A2. Concurrent use of std::cout is not a data race, but output from different threads can be interleaved, even within a line. A test that needs a fixed order must not depend on scheduling; collect the results and print them after join().",
None)

q("Thread lifecycle","Easy","C++11+","This code compiles without warnings. What happens when handle_request() returns?",
r"""void handle_request(int id)
{
    std::thread audit(write_audit_record, id);
    send_response(id);
}   // audit is destroyed here""",
"std::terminate() is called, ending the program",
["audit keeps running safely in the background","The destructor waits for audit to finish","audit is cancelled, and the request completes normally"],
"A std::thread that is still joinable, meaning it was neither joined nor detached, must not be destroyed: its destructor calls std::terminate(), which ends the whole program abruptly. The destructor does not wait and does not detach, so none of the gentler outcomes happen. The fix is to call audit.join() (or detach() if the thread truly is independent) on every path before the object is destroyed, or to use an RAII wrapper that joins in its destructor.",
[("abort", r"""#include <chrono>
#include <iostream>
#include <thread>
void write_audit_record(int) { std::this_thread::sleep_for(std::chrono::milliseconds(50)); }
void send_response(int) {}
void handle_request(int id)
{
    std::thread audit(write_audit_record, id);
    send_response(id);
}
int main() { handle_request(7); std::cout << "caught\n"; }""", None),
 ("nowarn", r"""#include <thread>
void write_audit_record(int) {}
void send_response(int) {}
void handle_request(int id)
{
    std::thread audit(write_audit_record, id);
    send_response(id);
}""", None)])

q("Thread lifecycle","Medium","C++11+","A desktop app froze while exporting a report, so a developer moved the export into a thread. The window still freezes for the whole export. Why?",
r"""void on_export_clicked()
{
    std::thread worker(export_report);
    worker.join();
    show_status("Export finished");
}""",
"join() blocks the UI thread until export ends",
["The thread does not start until join() is called","export_report() still runs on the UI thread","A new thread runs at a lower priority than the UI"],
"join() makes the calling thread wait until the joined thread has finished. The export does run on the new thread, but the UI thread is blocked inside join() for the whole export, so the window freezes exactly as before. Starting a thread only helps responsiveness if the starting thread carries on with other work. Here the UI thread should return to its event loop and learn about completion later, for example from a future or a message posted by the worker, with the thread joined at a point where waiting is acceptable.",
("out", r"""#include <chrono>
#include <iostream>
#include <thread>
int result = 0;
void export_report() { std::this_thread::sleep_for(std::chrono::milliseconds(100)); result = 42; }
int main()
{
    std::thread worker(export_report);
    worker.join();               // returns only after export_report() has finished
    std::cout << result;
}""", "42"))

q("Thread lifecycle","Medium","C++11+","What does this print?",
r"""void work() {}

int main()
{
    std::thread a(work);
    std::thread b(work);
    a.join();
    b.detach();
    std::cout << a.joinable() << b.joinable();
}""",
"00",
["01","10","11"],
"A std::thread is joinable only while it represents a thread of execution. join() waits for the thread and then ends that association, and detach() gives the thread away, so after either call the object no longer represents any thread and joinable() returns false. That is why cleanup code checks joinable() before calling join(): calling join() on an object that is not joinable throws std::system_error.",
[("out", r"""#include <iostream>
#include <thread>
void work() {}
int main()
{
    std::thread a(work);
    std::thread b(work);
    a.join();
    b.detach();
    std::cout << a.joinable() << b.joinable();
}""", "00"),
 ("out", r"""#include <iostream>
#include <system_error>
#include <thread>
void work() {}
int main()
{
    std::thread a(work);
    a.join();
    try { a.join(); } catch (const std::system_error &) { std::cout << "system_error"; }
}""", "system_error")])

q("Thread lifecycle","Hard","C++11+","A watchdog thread sometimes logs a garbled pump name, and occasionally the service crashes. What is the cause?",
r"""void start_watchdog(int timeout_ms)
{
    std::string name = "pump-3";
    std::thread([&] {
        std::this_thread::sleep_for(std::chrono::milliseconds(timeout_ms));
        log_timeout(name, timeout_ms);
    }).detach();
}""",
"It captures locals by reference, and they die on return",
["detach() copies captured variables into the thread","std::string cannot safely be read by another thread","The thread ends when the temporary std::thread is destroyed"],
"[&] captures name and timeout_ms by reference, so the lambda holds references into start_watchdog()'s stack frame. The function returns straight after detach(), those locals are destroyed, and the detached thread later reads through dangling references, which is undefined behaviour. detach() copies nothing, and destroying the std::thread handle after detach() does not affect the running thread. Capture by value instead, for example [name, timeout_ms], so the thread owns everything it uses.",
("asanret", r"""#include <chrono>
#include <iostream>
#include <string>
#include <thread>
void log_timeout(const std::string &n, int t) { std::cout << n << t << '\n'; }
void start_watchdog(int timeout_ms)
{
    std::string name = "pump-3";
    std::thread([&] {
        std::this_thread::sleep_for(std::chrono::milliseconds(100));
        log_timeout(name, timeout_ms);
    }).detach();
}
int main()
{
    start_watchdog(500);
    std::this_thread::sleep_for(std::chrono::milliseconds(600));
}""", "stack-use-after-return"))

q("Thread lifecycle","Medium","C++11+","A service detaches a heartbeat thread that writes a line every second. Its main() finishes its work after 3 seconds and returns. On mainstream platforms such as Linux and Windows, what happens to the heartbeat thread?",
r"""int main()
{
    std::thread(write_heartbeats).detach();
    run_jobs();      // takes about 3 seconds
    return 0;
}""",
"It is stopped along with the rest of the process",
["The process stays alive until the thread finishes","std::terminate() is called, since it is still running","It keeps running on its own after the process exits"],
"Returning from main() ends the program, and the operating system then tears down the whole process, including any detached threads still running, wherever they happen to be. A detached thread therefore gets no chance to finish or clean up, and if it touches global objects while they are being destroyed at exit, the behaviour is undefined. std::terminate() is not involved, because the std::thread object was detached. Ending main() with a sleep only hopes the thread is done; to stop such a thread reliably, signal it (for example with a std::atomic<bool> flag) and join it.",
("out", r"""#include <chrono>
#include <iostream>
#include <thread>
void write_heartbeats() { std::this_thread::sleep_for(std::chrono::seconds(1)); std::cout << "heartbeat\n"; }
int main()
{
    std::thread(write_heartbeats).detach();
    std::cout << "main done\n";
    return 0;
}""", "main done\n"))

q("Thread lifecycle","Medium","C++11+","During shutdown, a service starts a thread that flushes the final audit records to disk. Should that thread be detached?",
"",
"No: join it, as shutdown depends on it finishing",
["Yes: detached threads finish before the process exits","Yes: detaching makes the flush complete sooner","It makes no difference; both wait for the thread"],
"Detach is for self-contained background work whose completion does not affect correctness, such as optional monitoring. Here the audit records must reach disk before the process ends, and a detached thread offers no way to wait for that: if main() returns first, the process ends and the flush is cut short. Joining the thread makes shutdown wait until the flush has completed. Detaching does not speed anything up, and only join() waits.",
None)

q("RAII thread management","Hard","C++11+","parse_config() throws, and main() has a handler for it. What happens?",
r"""void process()
{
    std::thread t(prefetch);
    parse_config();     // throws std::runtime_error
    t.join();
}

int main()
{
    try { process(); }
    catch (const std::exception &) { std::cout << "caught\n"; }
}""",
"The program terminates before the handler runs",
["The handler runs, and t is joined automatically","The handler runs, and t is detached automatically","The handler runs, and t keeps running unowned"],
"The exception skips t.join(), and while the stack unwinds towards main(), t is destroyed while still joinable. Its destructor calls std::terminate(), so the program ends without ever printing caught. std::thread never joins or detaches by itself. The fix is to own the thread with an RAII object whose destructor joins it, so that every exit from process(), including an exception, waits for the thread.",
("abort", r"""#include <chrono>
#include <iostream>
#include <stdexcept>
#include <thread>
void prefetch() { std::this_thread::sleep_for(std::chrono::milliseconds(50)); }
void parse_config() { throw std::runtime_error("bad config"); }
void process()
{
    std::thread t(prefetch);
    parse_config();
    t.join();
}
int main()
{
    try { process(); }
    catch (const std::exception &) { std::cout << "caught\n"; }
}""", None))

q("RAII thread management","Medium","C++11+","scoped_thread joins its thread in the destructor if it is still joinable. Exceptions from flash() are caught by the caller. Which exits from update_firmware() wait for the worker to finish?",
r"""void update_firmware(const Image &img)
{
    scoped_thread logger{std::thread(stream_progress)};
    if (!img.valid())
        return;                 // early return
    flash(img);                 // may throw
}                               // normal exit""",
"Every one: normal, early return and exception",
["Only the normal exit at the closing brace","Normal and early returns, but not exceptions","None: the destructor must call detach() instead"],
"logger is a local object, and C++ destroys local objects on every way out of their scope: falling off the end, an early return, or stack unwinding when an exception propagates to a handler. Its destructor joins the thread, so each of these exits waits for the worker. This is the point of RAII: the cleanup is tied to the object's lifetime instead of to a join() call that some path might skip.",
("out", r"""#include <iostream>
#include <stdexcept>
#include <thread>
#include <utility>
class scoped_thread {
    std::thread t;
public:
    explicit scoped_thread(std::thread th) : t(std::move(th)) {}
    ~scoped_thread() { if (t.joinable()) { t.join(); std::cout << "joined\n"; } }
    scoped_thread(const scoped_thread &) = delete;
    scoped_thread &operator=(const scoped_thread &) = delete;
};
void stream_progress() {}
void update_firmware(int mode)
{
    scoped_thread logger{std::thread(stream_progress)};
    if (mode == 1) return;
    if (mode == 2) throw std::runtime_error("flash failed");
}
int main()
{
    update_firmware(0);
    update_firmware(1);
    try { update_firmware(2); } catch (const std::exception &) { std::cout << "caught\n"; }
}""", "joined\njoined\njoined\ncaught\n"))

q("RAII thread management","Hard","C++11+","A reviewer notices that this scoped_thread destructor calls join() without checking joinable() first. What happens when main() runs?",
r"""class scoped_thread {
    std::thread t;
public:
    explicit scoped_thread(std::thread th) : t(std::move(th)) {}
    ~scoped_thread() { t.join(); }
    scoped_thread(scoped_thread &&) = default;
};

int main()
{
    scoped_thread a{std::thread(work)};
    scoped_thread b = std::move(a);
}""",
"a's join() throws, and the program terminates",
["Nothing: join() on an empty thread does nothing","Both objects join the same worker, harmlessly","It does not compile: a moved-from object cannot be destroyed"],
"Moving a into b transfers the running thread to b, leaving a's std::thread empty and not joinable. b is destroyed first and joins the worker correctly. Then a's destructor calls join() on an object with no thread, which throws std::system_error; destructors are noexcept by default, so the exception calls std::terminate(). The joinable() check exists exactly for moved-from or already joined objects: if (t.joinable()) t.join();.",
("abort", r"""#include <iostream>
#include <thread>
#include <utility>
class scoped_thread {
    std::thread t;
public:
    explicit scoped_thread(std::thread th) : t(std::move(th)) {}
    ~scoped_thread() { t.join(); }
    scoped_thread(scoped_thread &&) = default;
};
void work() {}
int main()
{
    scoped_thread a{std::thread(work)};
    scoped_thread b = std::move(a);
}""", None))

q("RAII thread management","Medium","C++11+","scoped_thread owns a std::thread and joins it in its destructor. Its author deletes the copy constructor and copy assignment but keeps the move operations. Why can copying not be allowed?",
"",
"Only one object may own, and join, a thread",
["A copy would start the worker function again","Copies would safely share a single join() call","A copy would detach the original thread"],
"A running thread can be joined only once, so exactly one object may own it. Two scoped_thread copies would both claim the same thread and both try to join it. Copying would neither start a second worker nor detach the first: std::thread is move-only, so a thread cannot be copied at all, and a class holding one is not copyable by default either; the explicit = delete states the single-owner design clearly. Moving transfers ownership to the new object, which is why the move operations stay.",
[("fail", r"""#include <thread>
#include <utility>
class scoped_thread {
    std::thread t;
public:
    explicit scoped_thread(std::thread th) : t(std::move(th)) {}
    ~scoped_thread() { if (t.joinable()) t.join(); }
    scoped_thread(const scoped_thread &) = delete;
    scoped_thread &operator=(const scoped_thread &) = delete;
    scoped_thread(scoped_thread &&) = default;
};
void work() {}
int main() { scoped_thread a{std::thread(work)}; scoped_thread b = a; }""", None),
 ("fail", r"""#include <thread>
struct holder { std::thread t; };
int main() { holder a; holder b = a; }""", None),
 ("out", r"""#include <iostream>
#include <thread>
#include <utility>
class scoped_thread {
    std::thread t;
public:
    explicit scoped_thread(std::thread th) : t(std::move(th)) {}
    ~scoped_thread() { if (t.joinable()) t.join(); }
    scoped_thread(const scoped_thread &) = delete;
    scoped_thread &operator=(const scoped_thread &) = delete;
    scoped_thread(scoped_thread &&) = default;
    scoped_thread &operator=(scoped_thread &&) = default;
};
void work() {}
int main() { scoped_thread a{std::thread(work)}; scoped_thread b = std::move(a); std::cout << "moved"; }""", "moved")])
