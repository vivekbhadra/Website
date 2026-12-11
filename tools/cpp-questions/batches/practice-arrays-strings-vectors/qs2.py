# Part 2: string literals and std::array.

q("String literals","Easy","C++11+","What is the type of the string literal \"Hello\"?",
"",
"const char[6]", ["const char[5]","std::string","char[6]"],
"A string literal is an array of const char that includes the null terminator, so \"Hello\" has type const char[6]. It is not a std::string, although it can be used to initialise one. Its elements are const, which lets implementations place literals in read-only memory; attempting to modify one is undefined behaviour.",
("out", r"""#include <type_traits>
#include <iostream>
int main(){ static_assert(std::is_same<decltype("Hello"), const char(&)[6]>::value, ""); std::cout << "ok"; }""", "ok"))

q("String literals","Hard","C++11+","Which statement about line 1 is correct?",
r"""char greeting[] = "Hello";
const char* motto = "Hello";

greeting[0] = 'J';   // line 1""",
"greeting is a writable copy of the literal, so line 1 is fine",
["Line 1 is undefined behaviour, because greeting refers to the read-only literal","Line 1 changes every \"Hello\" in the program, because literals are shared","Line 1 does not compile, because string literals are const"],
"char greeting[] = \"Hello\"; creates a new 6-element array and copies the literal's characters into it, so greeting can be modified freely and now holds Jello. motto, by contrast, refers to the literal itself: motto[0] = 'J' does not compile because the characters are const, and forcing a write into a literal is undefined behaviour.",
[("out", r"""#include <iostream>
int main(){ char greeting[] = "Hello"; const char* motto = "Hello"; greeting[0] = 'J'; std::cout << greeting << ' ' << motto; }""", "Jello Hello"),
 ("fail", r"""int main(){ const char* motto = "Hello"; motto[0] = 'J'; }""", None)])

q("String literals","Medium","C++11+","Is it safe for callers to keep using the pointer that status_text() returns?",
r"""const char* status_text(int code) {
    if (code == 0) {
        return "OK";
    }
    return "ERROR";
}""",
"Yes: string literals exist for the whole program",
["No: the literal is destroyed when the function returns","Only if the caller copies the text before the next call","No: each call creates a new copy that the caller must free"],
"String literals have static storage duration: they exist from program start to program end, wherever they appear in the source. Returning a pointer to one is therefore safe. The same function would be broken if it returned a local char array, such as char buf[] = \"OK\"; return buf;, because the array is destroyed when the function returns.",
("out", r"""#include <iostream>
const char* status_text(int code) { if (code == 0) { return "OK"; } return "ERROR"; }
int main(){ const char* a = status_text(0); const char* b = status_text(1); std::cout << a << ' ' << b; }""", "OK ERROR"))

q("String literals","Hard","C++11+","What does the standard guarantee about same?",
r"""const char* a = "ready";
const char* b = "ready";
bool same = (a == b);""",
"Nothing: it may be true or false",
["It is always true, because identical literals are stored only once","It is always false, because each literal is a separate array","It is always true, because string literals have static storage duration"],
"a == b compares the two pointers, not the characters. Compilers often store identical literals once, as the assembly listing in Compiler Explorer shows, which makes the result true, but the standard does not guarantee it. Static storage duration means each literal lives for the whole program; it says nothing about whether identical literals share storage. To compare text, use std::strcmp(a, b) == 0, or compare std::string objects with ==.",
None)

q("std::array","Easy","C++11+","Compared with int ids[5], what does std::array<int, 5> ids provide?",
"",
"size() and bounds-checked access through at()",
["The ability to grow when more elements are added","Bounds checking on every [] access","Heap storage, so it can hold more elements"],
"std::array keeps the fixed, compile-time size and contiguous storage of a built-in array, but adds member functions such as size() and the bounds-checked at(), plus support for iterators and standard algorithms. It cannot grow; that is what std::vector is for. Its operator[] is unchecked, just like a built-in array.",
None)

q("std::array","Medium","C++11+","What does this code print?",
r"""std::array<int, 3> limits = {10, 20, 30};
try {
    std::cout << limits.at(3);
} catch (const std::out_of_range&) {
    std::cout << "bad index";
}""",
"bad index", ["30","An indeterminate value","Nothing: the behaviour is undefined"],
"The valid indices are 0, 1 and 2. at() checks the index at run time and throws std::out_of_range for 3, so the handler prints bad index. limits[3] would perform no check, and reading it would be undefined behaviour.",
("out", r"""#include <array>
#include <iostream>
#include <stdexcept>
int main(){ std::array<int, 3> limits = {10, 20, 30}; try { std::cout << limits.at(3); } catch (const std::out_of_range&) { std::cout << "bad index"; } }""", "bad index"))

q("std::array","Medium","C++11+","The number of channels is read from a configuration file at start-up. What happens with this declaration?",
r"""int n = read_channel_count();
std::array<double, n> samples;""",
"It does not compile: the size must be a compile-time constant",
["It creates an array of n doubles, sized when the line runs","It compiles, but the size is fixed at the first value of n","It creates an empty std::array that grows to n elements"],
"The size of a std::array is part of its type, so it must be a compile-time constant. A value read at run time cannot be used. When the number of elements is known only while the program runs, use std::vector<double> samples(n);, which allocates its storage dynamically.",
("fail", r"""#include <array>
int read_channel_count(){ return 4; }
int main(){ int n = read_channel_count(); std::array<double, n> samples; (void)samples; }""", None))

q("std::array","Medium","C++11+","Built with -Wall, GCC warns about this loop. Why, and what is the usual fix?",
r"""std::array<int, 5> numbers = {10, 20, 30, 40, 50};
for (int i = 0; i < numbers.size(); ++i) {
    std::cout << numbers[i] << ' ';
}""",
"Comparing int with the unsigned size() mixes signedness; use std::size_t",
["An int cannot be used to index a std::array; use numbers.at(i) instead","numbers.size() is only known at run time, so use the literal 5 instead","The loop reads past the end; the condition should be i <= numbers.size() - 1"],
"size() returns std::size_t, an unsigned type, so i < numbers.size() compares a signed int with an unsigned value, and GCC's -Wsign-compare, enabled by -Wall, flags it. Here the loop works, but mixing signed and unsigned values can give surprising results when a negative number is involved. Declaring the counter as std::size_t matches the type of size() and removes the warning.",
("warn", r"""#include <array>
#include <iostream>
int main(){ std::array<int, 5> numbers = {10, 20, 30, 40, 50}; for (int i = 0; i < numbers.size(); ++i) { std::cout << numbers[i] << ' '; } }""", "sign-compare"))

q("std::string","Medium","C++11+","A server reads usernames of unknown length from network requests. Which type should hold each username?",
"",
"std::string, because it grows to fit the text",
["char name[32], because a fixed buffer is fastest","std::array<char, 32>, because it adds bounds checking","const char*, pointing at a string literal"],
"The length is not known in advance, so any fixed-size buffer is either wasteful or too small, and copying a longer name into it overflows the buffer. std::string manages its own storage, grows as needed and keeps track of its length. std::array<char, 32> is still fixed-size; at() only reports bad indices, it does not make room for longer text.",
None)
