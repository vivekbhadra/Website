# Practice set "Arrays, Strings, and STL Vectors", second batch, part 2:
# std::vector, size and capacity, bounds errors and AI-assisted coding.

q("std::vector","Hard","C++11+","This loop should remove every negative reading. What does readings contain afterwards?",
r"""std::vector<int> readings = {-4, -2, 5, -1, 8};

for (std::size_t i = 0; i < readings.size(); ++i) {
    if (readings[i] < 0) {
        readings.erase(readings.begin() + i);
    }
}""",
"-2, 5, 8",
["5, 8","-2, 5, -1, 8","Undefined behaviour: erase invalidates the index i"],
"erase shifts every later element one place to the left, so the element after the erased one moves into index i, and ++i then skips it without checking. Here -4 is erased at index 0, -2 slides into index 0, and the loop moves on to index 1; -1 is still found and erased, which is why only -2 survives. An index is just a number, so nothing is invalidated and the behaviour is well defined, just wrong. Increment i only when nothing was erased, or, from C++20, use std::erase_if(readings, [](int r) { return r < 0; });.",
[("out", r"""#include <vector>
#include <iostream>
int main(){ std::vector<int> readings = {-4, -2, 5, -1, 8};
for (std::size_t i = 0; i < readings.size(); ++i) { if (readings[i] < 0) { readings.erase(readings.begin() + i); } }
for (int r : readings) std::cout << r << ' ';
std::vector<int> fixed = {-4, -2, 5, -1, 8};
for (std::size_t i = 0; i < fixed.size(); ) { if (fixed[i] < 0) fixed.erase(fixed.begin() + i); else ++i; }
for (int r : fixed) std::cout << r << ' '; }""", "-2 5 8 5 8 "),
 ("out", r"""#include <vector>
#include <iostream>
int main(){ std::vector<int> readings = {-4, -2, 5, -1, 8}; std::erase_if(readings, [](int r) { return r < 0; }); for (int r : readings) std::cout << r << ' '; }""", "5 8 ", "-std=c++20")])

q("std::vector","Medium","C++11+","A service reloads its list of allowed ports from configuration. What does allowed contain after the reload?",
r"""std::vector<int> allowed = {22, 80, 443, 8080};
// ... configuration reloaded ...
allowed = {80, 443};""",
"80, 443",
["22, 80, 443, 8080, 80, 443","80, 443, 443, 8080","It does not compile: a list can only initialise a vector"],
"Assigning a braced list to an existing vector replaces its entire contents, so allowed holds exactly 80 and 443 afterwards and size() is 2. Nothing is appended, and the old elements beyond the new size are not kept, which is the behaviour you want when configuration is reloaded. Assignment from a list after declaration is valid C++11, just like list initialisation. To add values instead of replacing them, call push_back.",
("out", r"""#include <vector>
#include <iostream>
int main(){ std::vector<int> allowed = {22, 80, 443, 8080}; allowed = {80, 443}; std::cout << allowed.size() << ':'; for (int p : allowed) std::cout << ' ' << p; }""", "2: 80 443"))

q("std::vector","Easy","C++11+","A report must print each measurement with its position, as in \"3: 41.5\". Which loop over the std::vector<double> v fits best?",
"",
"An index loop: for (std::size_t i = 0; i < v.size(); ++i)",
["A range-based loop: for (double x : v)","A range-based loop, because it also provides the position","An index loop: for (std::size_t i = 0; i <= v.size(); ++i)"],
"When the position matters, the traditional index loop gives it to you directly as i, and v[i] is the element at that position. A range-based for loop hands you each element but not its index, so you would have to maintain a separate counter. The condition must be i < v.size(): with <=, the last iteration reads v[v.size()], one past the end. Use the range-based loop when you only need the values.",
("out", r"""#include <vector>
#include <iostream>
int main(){ std::vector<double> v = {12.0, 7.5}; for (std::size_t i = 0; i < v.size(); ++i) std::cout << i << ": " << v[i] << ' '; }""", "0: 12 1: 7.5 "))

q("Size and capacity","Hard","C++11+","A renderer builds a list of visible objects every frame, and collect() appends them with push_back. Which version avoids allocating memory on most frames?",
r"""// Version 1
void frame() {
    std::vector<int> visible;
    collect(visible);
}

// Version 2
std::vector<int> visible;   // lives across frames

void frame() {
    visible.clear();
    collect(visible);
}""",
"Version 2: clear() empties the vector but keeps its capacity",
["Version 1: a local vector keeps its elements on the stack","Neither: every push_back allocates memory for its element","Version 1: each new vector reuses the previous frame's memory"],
"clear() removes all elements, so size() becomes 0, but leaves capacity() unchanged. Once Version 2 has grown to the largest frame so far, later frames fill the existing allocation without reallocating. Version 1 starts each frame with a new, empty vector whose elements are always dynamically allocated, not on the stack, and that memory is released when frame() returns, so the growth starts again every frame. push_back allocates only when size() would exceed capacity(). The trade-off is that Version 2 keeps its peak memory between frames.",
("out", r"""#include <vector>
#include <iostream>
std::vector<int> visible;
void collect(std::vector<int>& v) { for (int i = 0; i < 100; ++i) v.push_back(i); }
int main(){ collect(visible); auto cap = visible.capacity(); visible.clear(); std::cout << visible.size() << ' ' << (visible.capacity() == cap); collect(visible); std::cout << ' ' << (visible.capacity() == cap); }""", "0 1 1"))

q("Size and capacity","Medium","C++11+","After a burst of traffic, a queue's vector has a capacity of 4096 but holds only 10 elements. A developer adds the call below to release the unused memory. What does it do?",
r"""queue.reserve(16);""",
"Nothing: reserve never makes the capacity smaller",
["It shrinks the capacity to 16 and frees the rest","It throws std::length_error, because 16 < capacity()","It shrinks the capacity to exactly size(), which is 10"],
"reserve(n) only ever grows the allocation: when n is not greater than capacity(), the call has no effect, so the vector keeps its 4096-element block. std::length_error is thrown only when n exceeds max_size(). To ask for the memory back, call shrink_to_fit(), which is a non-binding request; libstdc++ (GCC) honours it and reduces the capacity to size(). Before shrinking, consider whether the next burst will simply grow the vector again.",
("out", r"""#include <vector>
#include <iostream>
int main(){ std::vector<int> queue(4096); queue.resize(10); queue.reserve(16); std::cout << queue.capacity(); queue.shrink_to_fit(); std::cout << ' ' << queue.capacity(); }""", "4096 10"))

q("Size and capacity","Medium","C++11+","A developer truncates a buffer and later extends it again, expecting the old values to reappear because the capacity has not changed. What does v contain?",
r"""std::vector<int> v = {10, 20, 30, 40};
v.resize(2);
v.resize(4);""",
"10, 20, 0, 0",
["10, 20, 30, 40","10, 20 and two indeterminate values","Undefined behaviour: the elements at 2 and 3 were destroyed"],
"resize(2) destroys the elements at indices 2 and 3; the capacity stays the same, but their values are gone. resize(4) then creates two new elements, and the int elements that resize adds are value-initialised, which means 0. They are never left indeterminate, unlike an uninitialised local array, and growing a vector again after shrinking it is perfectly valid. An unchanged capacity only means that no reallocation is needed; it does not preserve old contents.",
("out", r"""#include <vector>
#include <iostream>
int main(){ std::vector<int> v = {10, 20, 30, 40}; v.resize(2); v.resize(4); for (int x : v) std::cout << x << ' '; }""", "10 20 0 0 "))

q("Bounds errors","Hard","C++11+","This loop should print the buffer in reverse order. What is wrong with it?",
r"""std::vector<int> buf = {1, 2, 3};

for (std::size_t i = buf.size() - 1; i >= 0; --i) {
    std::cout << buf[i] << ' ';
}""",
"i >= 0 is always true for an unsigned i, so it runs past index 0",
["Nothing: it prints 3 2 1 and stops","It prints 3 2 and never reaches index 0","It does not compile, because an unsigned i cannot be compared with 0"],
"std::size_t is unsigned, so i >= 0 is always true. After buf[0] is printed, --i wraps round to the largest std::size_t value and the loop goes on reading buf[i] out of bounds, which is undefined behaviour; in practice it prints garbage and usually crashes. GCC warns with -Wextra (\"comparison of unsigned expression in '>= 0' is always true\", -Wtype-limits), but not with -Wall alone. A correct reverse loop tests before decrementing: for (std::size_t i = buf.size(); i > 0; --i) and uses buf[i - 1].",
[("asan", r"""#include <vector>
#include <iostream>
int main(){ std::vector<int> buf = {1, 2, 3}; for (std::size_t i = buf.size() - 1; i >= 0; --i) { std::cout << buf[i] << ' '; } }""", "heap-buffer-overflow"),
 ("warnx", r"""#include <vector>
#include <iostream>
void f(){ std::vector<int> buf = {1, 2, 3}; for (std::size_t i = buf.size() - 1; i >= 0; --i) { std::cout << buf[i] << ' '; } }""", "-Wtype-limits"),
 ("nowarnwall", r"""#include <vector>
#include <iostream>
void f(){ std::vector<int> buf = {1, 2, 3}; for (std::size_t i = buf.size() - 1; i >= 0; --i) { std::cout << buf[i] << ' '; } }""", None),
 ("out", r"""#include <vector>
#include <iostream>
int main(){ std::vector<int> buf = {1, 2, 3}; for (std::size_t i = buf.size(); i > 0; --i) { std::cout << buf[i - 1] << ' '; } }""", "3 2 1 ")])

q("Bounds errors","Medium","C++11+","In a request handler that works with a std::vector items, which access gains the most from using .at() instead of []?",
"",
"items[idx], where idx was parsed from the incoming request",
["items[i] inside for (std::size_t i = 0; i < items.size(); ++i)","items[0], immediately after checking that !items.empty()","items[items.size() - 1], after checking that items is not empty"],
"An index that comes from outside the program, such as a field in a request, can hold any value, so it must be checked, and .at() does that for you by throwing std::out_of_range instead of reading out of bounds. In the other three, the code has already established that the index is valid, so a second check adds nothing and [] is fine. Using .at() everywhere is not wrong, but deliberate checks where data enters the program are what actually prevent out-of-bounds bugs. Catch the exception and return an error response, or one bad request ends the whole service.",
None)

q("Bounds errors","Medium","C++11+","A command-line tool calls lookup() with an index taken from its arguments, and nothing in the program catches exceptions. What happens when the index is 7?",
r"""std::array<int, 5> table = {4, 8, 15, 16, 23};

int lookup(std::size_t idx) {
    return table.at(idx);
}""",
"at() throws std::out_of_range, and the uncaught exception ends the program",
["at() returns 0, because it substitutes a default for a bad index","It reads past the end of table and returns a garbage value","at() clamps the index, so it returns the last element, 23"],
"at() checks the index and throws std::out_of_range when it is not less than size(). If nothing catches the exception, std::terminate is called, which by default aborts the program; with GCC on Linux it prints \"terminate called after throwing an instance of 'std::out_of_range'\". at() never reads out of bounds, never clamps the index and never invents a value. A clear, immediate failure is far easier to diagnose than silent garbage, but a tool should still catch the exception and print a helpful message.",
("abort", r"""#include <array>
#include <cstddef>
#include <iostream>
std::array<int, 5> table = {4, 8, 15, 16, 23};
int lookup(std::size_t idx) { return table.at(idx); }
int main(){ int r = lookup(7); std::cout << "caught " << r; }""", None))

q("AI-assisted coding","Medium","C++11+","You paste a function into ChatGPT and ask whether it has any out-of-bounds access. It replies that the code is safe. What does that reply establish?",
"",
"Nothing definite: confirm it by testing, including edge cases",
["That no input can make the function access out of bounds","That it cannot crash, although it may still have logic bugs","That the code compiles cleanly with all warnings enabled"],
"An AI assistant typically reviews the source text and recognises risky patterns without running your program on your inputs, so it can miss bugs that depend on particular inputs, and it can also report problems that are not there. Treat the reply as a useful second opinion, then confirm with tests that include edge cases, such as an empty container and the largest valid index, and with tools that observe the running program, such as a debugger or a build with AddressSanitizer (-fsanitize=address). Neither a clean review nor a clean compile proves that out-of-bounds access cannot happen.",
None)

q("AI-assisted coding","Easy","C++11+","You want Copilot to generate a function for your project. Which comment prompt is most likely to give code you can use with little rework?",
"",
"// Sort a std::vector<int> of scores in descending order using a simple loop",
["// Sort the data efficiently, using any modern C++ features you like","// Write a generic sorting function that works for every container type","// Sort an array, choosing whatever order and algorithm seem best"],
"A specific prompt states the container, the element type, the order and any constraint on technique, so the generated code fits your types and your project without guesswork. Vague prompts leave the assistant to choose, and it may pick a different container, the opposite order, or constructs such as templates that you then have to unpick. Asking for a generic solution for every container invites exactly that. Whatever the prompt, review, compile and test the result.",
None)

q("AI-assisted coding","Medium","C++11+","ChatGPT tells you that after five push_back calls on an empty std::vector<int>, capacity() is always 8. How should you treat this claim?",
"",
"As implementation-specific: check your toolchain, but do not rely on it",
["As correct, because the standard requires capacity to double","As wrong, because capacity() always equals size() after push_back","As correct, but only when reserve() has been called first"],
"The standard requires push_back to take amortised constant time, which forces capacity to grow geometrically, but it does not fix the growth factor. libstdc++ (GCC) doubles, giving capacities of 1, 2, 4, 4 and 8 after each of the five calls, while Microsoft's library grows by about 1.5 times and ends with a different value. A quick test settles what your own toolchain does, but code should never depend on a particular capacity; if you need room for n elements, call reserve(n).",
("out", r"""#include <vector>
#include <iostream>
int main(){ std::vector<int> v; for (int i = 0; i < 5; ++i) { v.push_back(i); std::cout << v.capacity() << ' '; } }""", "1 2 4 4 8 "))
