# Practice set "Arrays, Strings, and STL Vectors", second batch (asv-049 onwards), part 1:
# arrays, strings and std::array.

q("Memory layout","Easy","C++11+","A data logger keeps 1000 samples in a C-style array of float, which is 4 bytes on this platform. For extra precision the element type is changed to double, which is 8 bytes here. How much memory does the array occupy now?",
r"""double samples[1000];""",
"8000 bytes",
["4000 bytes","1000 bytes","It depends on how many samples have been stored"],
"An array is one contiguous block whose size is the number of elements multiplied by the size of each element: 1000 x 8 = 8000 bytes, twice the 4000 bytes the float version needed. The size is fixed by the declaration, not by how many samples have been written so far. On memory-constrained devices, redo this arithmetic whenever an element type changes, because the cost scales with the array length. The C++ standard does not fix the sizes of float and double, which is why the prompt states them.",
("out", r"""#include <iostream>
static_assert(sizeof(double) == 8, "");
int main(){ double samples[1000]; std::cout << sizeof(samples); }""", "8000"))

q("C-style arrays","Medium","C++11+","A firmware update enlarges a buffer from 5 to 8 channels, but only the declaration was changed. What is the effect?",
r"""int levels[8] = {};   // was: int levels[5] = {};

for (int i = 0; i < 5; ++i) {
    levels[i] = read_channel(i);
}""",
"Channels 5 to 7 are never read and stay 0",
["Channels 5 to 7 are never read and hold garbage values","The loop now writes past the end of levels","It does not compile until the loop limit is changed to 8"],
"A C-style array does not carry its size, so the loop runs exactly as far as its hard-coded limit says: indices 0 to 4. levels is declared with = {}, so the three new elements are zero-initialised and simply never updated, which is a silent bug rather than a crash. Nothing is written out of bounds, and no rule ties a loop limit to an array size. Avoid repeating the number: use std::array<int, 8> levels{}; and loop while i < levels.size(), or define the count once as a named constant.",
("out", r"""#include <iostream>
int read_channel(int i) { return i + 1; }
int main(){ int levels[8] = {}; for (int i = 0; i < 5; ++i) { levels[i] = read_channel(i); } for (int x : levels) std::cout << x << ' '; }""", "1 2 3 4 5 0 0 0 "))

q("C-style arrays","Hard","C++11+","This code builds and runs with g++ on Linux, but the Windows build with MSVC rejects it. What is the reason?",
r"""std::size_t n = read_sensor_count();   // known only at run time
int readings[n];""",
"Standard C++ needs a constant size; g++ allows this as an extension",
["MSVC requires n to be an int rather than a std::size_t","MSVC requires an initialiser, as in int readings[n] = {};","MSVC rejects it because Windows threads have smaller stacks"],
"In standard C++ the size of a built-in array must be a constant known at compile time. A size computed at run time makes this a variable-length array, which GCC accepts as an extension without any warning by default; with -pedantic it warns \"ISO C++ forbids variable length array\" (flag -Wvla). MSVC does not support the extension, so the code is not portable. The type of n and the lack of an initialiser are not the problem. Use std::vector<int> readings; readings.resize(n);, which is sized at run time and keeps a large, input-controlled block off the stack.",
[("out", r"""#include <cstddef>
#include <iostream>
std::size_t read_sensor_count() { return 4; }
int main(){ std::size_t n = read_sensor_count(); int readings[n]; readings[0] = 7; std::cout << readings[0]; }""", "7"),
 ("nowarn", r"""#include <cstddef>
std::size_t read_sensor_count();
void f(){ std::size_t n = read_sensor_count(); int readings[n]; readings[0] = 1; (void)readings; }""", None),
 ("failpedantic", r"""#include <cstddef>
std::size_t read_sensor_count();
void f(){ std::size_t n = read_sensor_count(); int readings[n]; readings[0] = 1; (void)readings; }""", None)])

q("C-style strings","Medium","C++11+","A unit test builds a binary message that contains a zero byte, and uses std::strlen to work out how many bytes to send. What value does len get?",
r"""char payload[] = "AB\0CD";
std::size_t len = std::strlen(payload);""",
"2", ["5","6","3"],
"std::strlen counts the characters before the first '\\0' it finds, so it stops after \"AB\" and returns 2. The literal does represent 5 characters, and payload has 6 elements including the terminator the compiler appends, but strlen uses neither number. Binary data that may contain zero bytes must carry its length separately, for example sizeof(payload) - 1 here, or be stored in a std::vector<char>. Tests that use strlen on binary data silently send truncated messages, so assert the size.",
("out", r"""#include <cstring>
#include <iostream>
int main(){ char payload[] = "AB\0CD"; std::size_t len = std::strlen(payload); std::cout << len << ' ' << sizeof(payload) << ' ' << sizeof(payload) - 1; }""", "2 6 5"))

q("std::array","Medium","C++11+","A calibration step should double every gain. After it runs, the gains are unchanged. Why?",
r"""std::array<int, 4> gains = {3, 5, 7, 9};

for (int g : gains) {
    g *= 2;
}""",
"g is a copy of each element, so only the copy changes",
["std::array elements become const once initialised","Elements of a std::array can be changed only through at()","Range-based loops cannot modify elements; use an index loop"],
"In for (int g : gains), g is a new int initialised from each element in turn, so g *= 2 doubles the copy and the array is never touched. A range-based loop can modify the elements when the loop variable is a reference: for (int& g : gains) { g *= 2; }. An index loop with gains[i] *= 2 also works, and the elements of a non-const std::array are ordinary modifiable ints. GCC compiles the original loop without a warning, even with -Wall -Wextra, so this bug is easy to miss in review.",
[("out", r"""#include <array>
#include <iostream>
int main(){ std::array<int, 4> gains = {3, 5, 7, 9}; for (int g : gains) { g *= 2; } for (int g : gains) std::cout << g << ' ';
for (int& g : gains) { g *= 2; } for (int g : gains) std::cout << g << ' '; }""", "3 5 7 9 6 10 14 18 "),
 ("nowarn", r"""#include <array>
void f(){ std::array<int, 4> gains = {3, 5, 7, 9}; for (int g : gains) { g *= 2; } }""", None)])

q("std::array","Medium","C++11+","A service stores (1) the red, green and blue channels of a colour and (2) the lines of a log file read at start-up. Which choice of containers fits best?",
"",
"std::array<int, 3> for the colour; std::vector<std::string> for the lines",
["std::vector<int> for the colour; std::array<std::string, 1000> for the lines","std::array for both, with the log array sized for the largest expected file","C-style arrays for both, since they avoid the overhead of the library types"],
"A colour always has exactly three channels, so the size is known at compile time, and std::array<int, 3> stores them without a separate allocation while still offering size() and at(). The number of log lines is known only once the file has been read, so std::vector<std::string> fits, because it grows as lines are added. An array sized for the largest expected file wastes memory for small files and still fails for a larger one. std::array is as compact as the equivalent C-style array, so raw arrays gain nothing and lose size() and at().",
("out", r"""#include <array>
#include <iostream>
int main(){ std::cout << (sizeof(std::array<int, 3>) == sizeof(int[3])); }""", "1"))

q("std::string","Medium","C++11+","A log filter should count the lines that contain \"ERROR\". Which lines does this condition actually count?",
r"""if (line.find("ERROR")) {
    ++error_count;
}""",
"Every line except those that begin with ERROR",
["Exactly the lines that contain ERROR anywhere","Only the lines that begin with ERROR","None: it does not compile, because find does not return a bool"],
"find returns the index of the first match, or std::string::npos when there is none, and the if converts that number to bool, where any non-zero value is true. npos is non-zero, so lines without ERROR are counted, while a match at index 0 gives false, so lines that start with ERROR, often the most important ones, are skipped. The conversion is legal, and GCC gives no warning even with -Wall -Wextra. Write if (line.find(\"ERROR\") != std::string::npos).",
[("out", r"""#include <string>
#include <iostream>
int main(){ const char* lines[] = {"ERROR: disk", "WARN: no ERROR here", "INFO: ok"}; for (auto l : lines) { std::string line = l; std::cout << (line.find("ERROR") ? 1 : 0); } }""", "011"),
 ("nowarn", r"""#include <string>
bool f(const std::string& line){ if (line.find("ERROR")) return true; return false; }""", None)])

q("std::string","Easy","C++11+","A configuration loader copies a default host name and edits the copy. What does this print?",
r"""std::string default_host = "alpha.local";
std::string host = default_host;
host.replace(0, 5, "beta");
std::cout << default_host << ' ' << host;""",
"alpha.local beta.local",
["beta.local beta.local","alpha.local alpha.local","Undefined behaviour: both strings share one buffer"],
"Copying a std::string creates an independent string with its own characters, so changing host leaves default_host as it was. replace(0, 5, \"beta\") swaps the five characters of \"alpha\" for the four characters of \"beta\", and the string shrinks to fit. The two strings never share storage, so there is nothing undefined here. This value behaviour, together with automatic memory management, is what makes std::string so much easier to use correctly than a char array.",
("out", r"""#include <string>
#include <iostream>
int main(){ std::string default_host = "alpha.local"; std::string host = default_host; host.replace(0, 5, "beta"); std::cout << default_host << ' ' << host; }""", "alpha.local beta.local"))
