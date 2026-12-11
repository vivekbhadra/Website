# Part 4: size and capacity, bounds errors, AI-assisted coding.

q("Size and capacity","Medium","C++11+","What is wrong with this code?",
r"""std::vector<int> v;
v.reserve(100);
v[0] = 42;""",
"size() is still 0, so v[0] does not exist: undefined behaviour",
["Nothing: v[0] becomes 42 and v.size() becomes 1","reserve throws, because 100 is larger than the current size","Nothing: after reserve, both v[0] and v.at(0) are valid"],
"reserve only allocates memory for future elements; it does not create any, so the size stays 0. Writing v[0] accesses an element that does not exist, which is undefined behaviour, and v.at(0) would throw std::out_of_range. Add elements with push_back after reserve, or use resize(100) if you want 100 elements that you can then assign.",
("assertfail", r"""#include <vector>
int main(){ std::vector<int> v; v.reserve(100); v[0] = 42; return v.size() == 0 ? 0 : 1; }""", None))

q("Size and capacity","Medium","C++11+","What does v contain after these calls?",
r"""std::vector<int> v = {1, 2, 3};
v.resize(5, 9);
v.resize(4);""",
"1, 2, 3, 9", ["1, 2, 3, 9, 9","1, 2, 3, 0","9, 9, 9, 9"],
"resize(5, 9) grows the vector to 5 elements and gives the two new ones the value 9, so v holds 1, 2, 3, 9, 9. resize(4) then removes elements from the end until 4 remain. Existing elements are never changed by resize; only elements that are added or removed at the end are affected.",
("out", r"""#include <vector>
#include <iostream>
int main(){ std::vector<int> v = {1, 2, 3}; v.resize(5, 9); v.resize(4); for (int x : v) std::cout << x << ' '; }""", "1 2 3 9 "))

q("Size and capacity","Medium","C++11+","After this code, what are v.size() and v.capacity()?",
r"""std::vector<int> v;
v.reserve(50);
for (int i = 0; i < 40; ++i) {
    v.push_back(i);
}
v.resize(10);""",
"size() is 10, and capacity() is still at least 50",
["size() is 10, and capacity() shrinks to 10","size() is 40, because resize cannot remove elements","size() is 10, and capacity() becomes 40"],
"reserve(50) gives a capacity of at least 50, and 40 push_back calls fit within it. resize(10) removes the last 30 elements, so the size is 10, but the vector keeps its allocated memory: shrinking the size does not reduce the capacity. This lets the vector grow again without reallocating.",
("out", r"""#include <vector>
#include <iostream>
int main(){ std::vector<int> v; v.reserve(50); for (int i = 0; i < 40; ++i) { v.push_back(i); } v.resize(10); std::cout << v.size() << ' ' << (v.capacity() >= 50); }""", "10 1"))

q("Size and capacity","Hard","C++11+","A loader appends one million records to a vector with push_back, without calling reserve. Which statement is accurate?",
"",
"Capacity grows geometrically, so reallocations are rare; reserve avoids them",
["It reallocates on every push_back, copying all existing elements each time","push_back fails once the initial capacity is used up, so reserve is mandatory","reserve would make every push_back bounds-checked, so it would be slower"],
"When the capacity runs out, std::vector allocates a larger block, typically double the size with GCC and Clang (MSVC grows by 1.5 times), and moves the elements across. Growing geometrically means one million push_back calls cause only about 21 reallocations with libstdc++, not a million. Each reallocation still copies or moves every element, so when the final count is known, reserve(1000000) up front avoids that work entirely.",
("out", r"""#include <vector>
#include <iostream>
int main(){ std::vector<int> v; int reallocs = 0; std::size_t cap = v.capacity(); for (int i = 0; i < 1000000; ++i) { v.push_back(i); if (v.capacity() != cap) { ++reallocs; cap = v.capacity(); } } std::cout << reallocs; }""", "21"))

q("Bounds errors","Hard","C++11+","This helper returns the most recent reading. What happens when it is called with an empty vector?",
r"""int latest(const std::vector<int>& readings) {
    return readings[readings.size() - 1];
}""",
"size() - 1 wraps to a huge value, so the read is out of bounds",
["It returns 0, because operator[] on an empty vector yields 0","It throws std::out_of_range, because the vector is empty","It reads index -1, the element just before the vector's first one"],
"size() returns the unsigned type std::size_t, so 0 - 1 does not give -1; it wraps around to the largest std::size_t value. operator[] performs no check, so the function reads far outside the vector, which is undefined behaviour. Check for emptiness first, for example if (readings.empty()) return a default or report an error, or use readings.back() only after that check.",
("assertfail", r"""#include <vector>
int latest(const std::vector<int>& readings) { return readings[readings.size() - 1]; }
int main(){ std::vector<int> v; return latest(v); }""", None))

q("Bounds errors","Easy","C++11+","Which access throws std::out_of_range when i is not a valid index of the vector v?",
"",
"v.at(i)", ["v[i]","Both v[i] and v.at(i)","Neither: an invalid index always causes a segmentation fault"],
"at() checks the index against size() at run time and throws std::out_of_range when it is invalid. operator[] does no check, so an invalid index is undefined behaviour, which may or may not crash. Use at() where an invalid index is possible and should be handled.",
[("out", r"""#include <vector>
#include <stdexcept>
#include <iostream>
int main(){ std::vector<int> v{1, 2, 3}; try { (void)v.at(5); } catch (const std::out_of_range&) { std::cout << "thrown"; } }""", "thrown")])

q("Bounds errors","Easy","C++11+","A test reads data[10] from a std::array<int, 3> using operator[], and the test passes. What does that tell you?",
"",
"Nothing reliable: the read is undefined behaviour",
["The read is safe, because the program did not crash","The compiler must have checked the index and corrected it","std::array grew to make room for index 10"],
"An out-of-bounds read through operator[] is undefined behaviour. The program may print garbage, crash with a segmentation fault, or run normally, and the outcome can change with the compiler, the optimisation level or unrelated code changes. A passing test hides the bug rather than proving the code correct. Use at() or check the index.",
None)

q("Bounds errors","Easy","C++11+","A program dies with \"Segmentation fault (core dumped)\". Which tool shows you the line of code where the crash happened?",
"",
"gdb, the GNU Debugger", ["Compiler Explorer (godbolt.org)","An AI assistant such as Copilot","cpp.sh"],
"A debugger such as gdb runs the program, stops at the fault and shows the call stack, including the source line, provided the program was compiled with -g. Compiler Explorer is mainly for inspecting the generated assembly and gives no call stack for a crash, cpp.sh only compiles and runs code, and an AI assistant can suggest likely causes from the source but cannot observe the crash.",
None)

q("AI-assisted coding","Medium","C++11+","Copilot generated this function. The build fails with \"'min_element' is not a member of 'std'\". What is the cause?",
r"""#include <iostream>
#include <numeric>
#include <vector>

int smallest(const std::vector<int>& v) {
    return *std::min_element(v.begin(), v.end());
}""",
"The header that declares std::min_element is not included",
["std::min_element requires -std=c++20","std::min_element works only with std::array","<numeric> must be included after <vector>"],
"The compiler reports that a std name does not exist when the header that declares it has not been included: std::min_element and std::max_element are declared in <algorithm>, while std::accumulate is in <numeric>. Generated code often compiles on one compiler only because a header happened to be included indirectly, and then fails elsewhere. Always check that every standard facility the code uses has its header included explicitly. The function also has a second bug to catch in review: for an empty vector, min_element returns v.end(), and dereferencing it is undefined behaviour.",
[("fail", r"""#include <iostream>
#include <numeric>
#include <vector>
int smallest(const std::vector<int>& v) { return *std::min_element(v.begin(), v.end()); }
int main(){ return smallest({3, 1, 2}); }""", None),
 ("out", r"""#include <algorithm>
#include <iostream>
#include <vector>
int smallest(const std::vector<int>& v) { return *std::min_element(v.begin(), v.end()); }
int main(){ std::cout << smallest({3, 1, 2}); }""", "1")])

q("AI-assisted coding","Easy","C++11+","Which way of using AI-generated code is sound engineering practice?",
"",
"Read it, compile it, test it, and rewrite parts you do not yet understand",
["Accept it if it compiles without warnings","Prefer it over hand-written code, because it uses advanced features","Ask the assistant whether its code is correct, and use it if it says yes"],
"An AI assistant is a fast way to get a first draft, but it can produce code with missing headers, unsafe access or constructs you are not ready to maintain, and it can be confidently wrong about its own output. Treat its code as you would a colleague's: read it, build and run it with tests, and refactor it to match your level and the project's standards.",
None)

q("AI-assisted coding","Medium","C++11+","Why does it help to tell an AI assistant \"Do not use templates or iterators; use index-based loops\" while you are learning?",
"",
"It keeps the code at a level you can verify and maintain",
["Index-based loops always run faster than iterator-based ones","Templates and iterators are deprecated in modern C++","The assistant cannot generate correct code that uses templates"],
"AI tools often reach for templates, iterators, lambdas and library algorithms, which are valid C++ but may be beyond what you can confidently check. Code you cannot verify is code you cannot trust. Stating constraints in the prompt produces code you can understand, test and fix yourself. Templates and iterators are not deprecated, and neither style is inherently faster.",
None)
