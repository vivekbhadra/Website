# Practice set "Arrays, Strings, and STL Vectors", third batch (asv-069 onwards):
# conceptual questions on parts of the topic that earlier batches did not test.

q("Memory layout","Medium","C++11+","A team's network code assumes that int is 4 bytes on every platform the product will ever support. What does the C++ standard say about the size of int?",
r"""""",
"It is not fixed; it varies between platforms",
["It is always 4 bytes, on every platform","It always matches the size of a pointer","It is 4 bytes on 32-bit and 8 bytes on 64-bit systems"],
"The standard fixes sizeof(char) at 1 and sets only minimum ranges for the other integer types, so int must be at least 16 bits wide, but its exact size is up to the implementation. On today's mainstream platforms, including x86-64 Linux and 64-bit Windows, int is 4 bytes while pointers are 8 bytes, so int is neither pointer-sized nor 8 bytes there. The assumption therefore usually holds, but nothing guarantees it. Check sizes with sizeof, or state the assumption with static_assert(sizeof(int) == 4) so that a port to a different platform fails to compile instead of silently misreading data. For data formats, fixed-width types such as std::int32_t from <cstdint> make the size explicit.",
[("out", r"""#include <iostream>
int main(){ std::cout << sizeof(int) << ' ' << sizeof(void*) << ' ' << sizeof(char); }""", "4 8 1"),
 ("fail", r"""static_assert(sizeof(int) == 8, "int is not 8 bytes here");
int main(){}""", None)])

q("std::vector","Medium","C++11+","An interviewer asks which of these store their elements in one contiguous block of memory, the way a C-style array does.",
r"""int a[8];
std::array<int, 8> b;
std::vector<int> c(8);""",
"All three, and c stays contiguous as it grows",
["Only a and b, because c can grow","Only a, because b and c are library classes","a and b, and c only until it first reallocates"],
"All three keep their elements next to each other in memory, so element i is at the start address plus i times the element size. std::array keeps its fixed number of elements contiguously, just like a built-in array. std::vector also keeps its elements in one contiguous block: when it grows beyond its capacity it allocates a new, larger block and moves or copies every element into it, so the elements are contiguous again afterwards. This is why indexing is a constant-time address calculation in all three, and also why a reallocation invalidates references to a vector's elements.",
("out", r"""#include <array>
#include <iostream>
#include <vector>
int main(){
    int a[8] = {}; std::array<int, 8> b{}; std::vector<int> c(8);
    bool ok = true;
    for (int i = 0; i < 8; ++i) { ok = ok && &a[i] == &a[0] + i && &b[i] == &b[0] + i && &c[i] == &c[0] + i; }
    for (int i = 0; i < 1000; ++i) { c.push_back(i); }
    for (std::size_t i = 0; i < c.size(); ++i) { ok = ok && &c[i] == &c[0] + i; }
    std::cout << ok;
}""", "1"))

q("std::string","Easy","C++11+","A request handler reuses one std::string buffer and calls clear() before each new request. What do buf.length() and buf.empty() return right after the call?",
r"""std::string buf = "GET /index.html";
buf.clear();""",
"length() is 0 and empty() is true",
["length() is 15 and empty() is true","length() is 15 and empty() is false","length() is 0 and empty() is false"],
"clear() removes every character, so the length becomes 0, and empty() returns true exactly when the length is 0. It does not overwrite the characters with spaces or '\\0' while keeping the length, which is how a fixed char buffer is often reset. Reusing a cleared string is a common way to avoid allocating memory for every request: existing implementations keep the allocated storage on clear(), although for std::string the standard does not explicitly require it.",
("out", r"""#include <iostream>
#include <string>
int main(){ std::string buf = "GET /index.html"; std::cout << buf.length() << ' '; buf.clear(); std::cout << buf.length() << ' ' << buf.empty() << ' ' << (buf.capacity() >= 15); }""", "15 0 1 1"))

q("Bounds errors","Hard","C++11+","On x86-64 Linux, a test that reads one element past the end of a local int array gets an unexpected value and carries on, but a test that reads 10 million elements past the end dies with \"Segmentation fault\". What explains the difference?",
r"""int counts[3] = {1, 2, 3};
int a = counts[3];          // test 1: wrong value, no crash
int b = counts[10000000];   // test 2: segmentation fault""",
"Only test 2 touches memory the process has not mapped",
["Reading one element past the end is allowed by the standard","The compiler adds a spare element after every array","Small overruns are detected and corrected at run time"],
"Both reads are undefined behaviour; neither is allowed. A segmentation fault is raised only when the program touches an address it has no permission to use, such as an unmapped page. The element just past a local array lies in stack memory that belongs to the program, such as another variable or saved data, so the read simply returns whatever is there. Ten million ints (40 MB) past the end typically lands outside any memory the process has mapped, so the hardware traps it. A clean run therefore proves nothing about small overruns: AddressSanitizer (-fsanitize=address) reports the one-element read immediately. A one-element write is caught only sometimes, for example by the stack protector that GCC enables by default on many Linux distributions, which aborts with \"stack smashing detected\" when the function returns.",
[("out", r"""#include <iostream>
int main(){ int counts[3] = {1, 2, 3}; volatile int i = 3; volatile int a = counts[i]; (void)a; std::cout << "done"; }""", "done"),
 ("segv", r"""#include <iostream>
int main(){ int counts[3] = {1, 2, 3}; volatile long i = 10000000; volatile int b = counts[i]; (void)b; std::cout << "done"; }""", None),
 ("asan", r"""#include <iostream>
int main(){ int counts[3] = {1, 2, 3}; volatile int i = 3; volatile int a = counts[i]; (void)a; std::cout << "done"; }""", "stack-buffer-overflow"),
 ("abort", r"""#include <iostream>
int main(){ int counts[3] = {}; volatile int i = 3; counts[i] = 1; std::cout << counts[0]; }""", None)])

q("Bounds errors","Medium","C++11+","A Linux service sometimes reports a wrong total. You suspect it reads past the end of a std::vector<int> that was created with exactly n elements, but the program never crashes. Which tool can report the bad read while the program runs?",
r"""std::vector<int> values(n);
// ...
int total = 0;
for (std::size_t i = 0; i <= n; ++i) {
    total += values[i];
}""",
"Valgrind, which checks every memory access as the program runs",
["gdb, which prints a backtrace of the bad read when the program exits","Compiler Explorer, which shows the bad read in the assembly","-Wall, which makes GCC warn about every out-of-bounds index"],
"Valgrind's default tool, Memcheck, runs the program on a simulated CPU and checks every memory access, so reading the int just past the vector's heap block is reported as \"Invalid read of size 4\", with the source line if you build with -g, even though the program carries on. gdb shows where a program stopped, which helps with a crash, but this read does not crash. Compiler Explorer shows the compiled code, and GCC warnings catch only some out-of-bounds indices that are known at compile time. Memcheck checks heap blocks, so it does not catch overruns of local arrays, and it does not report a read inside a vector's spare capacity as invalid; AddressSanitizer (-fsanitize=address) and .at() cover more of these cases.",
[("valgrind", r"""#include <iostream>
#include <vector>
int main(){ std::size_t n = 3; std::vector<int> values(n, 1); int total = 0;
    for (std::size_t i = 0; i <= n; ++i) { total += values[i]; }
    std::cout << (total != 0) << '\n'; }""", "Invalid read of size 4"),
 ("valgrindok", r"""#include <iostream>
int main(){ int guard = 1; int a[3] = {1, 2, 3}; volatile int i = 3; int x = a[i]; std::cout << (x + guard != 0) << '\n'; }""", None)])

q("AI-assisted coding","Easy","C++11+","In a project that also contains older C code, Copilot keeps suggesting char buffers and strcpy in a new C++ file, although you want std::string. What is the most likely reason?",
r"""""",
"It uses the code in your open files as context",
["It only knows C, so it rewrites every request as C","It has detected that your compiler lacks std::string","It chooses a coding style at random for each suggestion"],
"Copilot builds its suggestions from context: the file you are editing, including your comments, and other files open in the editor. When that context is full of C-style code, it tends to continue in the same style. This is why it helps to start an experiment in a new folder or close unrelated files, and to say what you want in the prompt, for example \"// Use std::string, not char arrays\". Whatever it suggests, review the code before you accept it.",
None)

q("AI-assisted coding","Medium","C++11+","Copilot generated this function together with the comment above it. A caller can pass any index. What should the reviewer conclude?",
r"""// Returns the reading at index i.
// Uses .at() so that an invalid index throws std::out_of_range.
int reading_at(const std::vector<int>& readings, std::size_t i)
{
    return readings[i];
}""",
"The comment is wrong: [] does not check the index",
["It is safe: the comment says the index is checked","It is safe: [] on a vector checks bounds like .at()","It is safe: it builds cleanly with -Wall -Wextra"],
"An AI assistant's comments describe what it meant to write, not necessarily what the code does, so review the code against them. Here the code uses operator[], which performs no bounds check: an invalid i is undefined behaviour and may return garbage or crash, and nothing is thrown. Either change the body to return readings.at(i); so that the comment becomes true, or correct the comment and validate i. A clean build proves nothing here, because GCC compiles this without a warning even with -Wall -Wextra. A test that passes an invalid index exposes the mismatch at once.",
[("nowarn", r"""#include <cstddef>
#include <vector>
int reading_at(const std::vector<int>& readings, std::size_t i) { return readings[i]; }""", None),
 ("assertfail", r"""#include <cstddef>
#include <iostream>
#include <vector>
int reading_at(const std::vector<int>& readings, std::size_t i) { return readings[i]; }
int main(){ std::vector<int> v = {1, 2, 3}; std::cout << reading_at(v, 3); }""", None),
 ("out", r"""#include <cstddef>
#include <iostream>
#include <stdexcept>
#include <vector>
int reading_at(const std::vector<int>& readings, std::size_t i) { return readings.at(i); }
int main(){ std::vector<int> v = {1, 2, 3}; try { reading_at(v, 3); } catch (const std::out_of_range&) { std::cout << "out_of_range"; } }""", "out_of_range")])

q("AI-assisted coding","Medium","C++11+","You ask ChatGPT to generate unit tests for this function. Which set of test cases covers its boundaries best?",
r"""// Returns the sample at index i; throws std::out_of_range for a bad index.
int sample_at(const std::vector<int>& samples, std::size_t i)
{
    return samples.at(i);
}""",
"Index 0, size() - 1 and size(), plus an empty vector",
["Several random indices between 0 and size() - 1","Index 0 only, since every element is read the same way","Index size() - 1 only, since the last element is the risky one"],
"Indexing bugs cluster at the edges, so good tests check the first valid index (0), the last valid index (size() - 1), the first invalid index (size(), which must throw std::out_of_range), and an empty vector, where no index is valid. Random indices inside the valid range may miss 0 and size() - 1 and can never reach size() or the empty case, and testing a single index misses the others. When an AI assistant generates tests, check that it includes these cases and that the expected results are right, for example that size() is expected to throw rather than to return a value. Asking for boundary and invalid indices explicitly in the prompt makes this more likely.",
("out", r"""#include <cstddef>
#include <iostream>
#include <stdexcept>
#include <vector>
int sample_at(const std::vector<int>& samples, std::size_t i) { return samples.at(i); }
bool throws(const std::vector<int>& v, std::size_t i) { try { sample_at(v, i); } catch (const std::out_of_range&) { return true; } return false; }
int main(){
    std::vector<int> v = {4, 5, 6}, empty;
    std::cout << sample_at(v, 0) << ' ' << sample_at(v, v.size() - 1) << ' ' << throws(v, v.size()) << ' ' << throws(empty, 0);
}""", "4 6 1 1"))
