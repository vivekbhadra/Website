# Practice set: "Arrays, Strings, and STL Vectors", part 1: arrays and C-style strings.

q("Memory layout","Easy","C++11+","An int array begins at address 0x2000, and int is 4 bytes on this platform. At what address does readings[3] begin?",
r"""int readings[8];""",
"0x200C", ["0x2003","0x2010","0x2004"],
"An element's address is the base address plus the index multiplied by the element size: 0x2000 + 3 * 4 = 0x200C. 0x2003 would be right only for 1-byte elements such as char, where index and byte offset coincide. 0x2010 is the address of readings[4].",
("out", r"""#include <iostream>
int main(){ int readings[8]; std::cout << (reinterpret_cast<char*>(&readings[3]) - reinterpret_cast<char*>(&readings[0])); }""", "12"))

q("Memory layout","Medium","C++11+","An interviewer asks why reading arr[i] takes the same time whether i is 0 or 999999. What is the best answer?",
"",
"Its address is base + i * element size, so no traversal is needed",
["The compiler stores every element's address in a lookup table","The elements are linked nodes, and the CPU walks them in parallel","Only char arrays are constant-time; other types must be searched"],
"Array elements are stored contiguously, so the position of any element follows directly from the base address, the index and the element size. Accessing arr[999999] is a single address calculation, just like arr[0]. This direct mapping from index to offset is what makes array indexing both simple and fast.",
None)

q("Array initialisation","Medium","C++11+","What values does retries hold?",
r"""int retries[6] = {3, 1};""",
"3, 1, 0, 0, 0, 0",
["3, 1, followed by four indeterminate values","3, 1, 3, 1, 3, 1","None: it does not compile, because the list must have 6 values"],
"When an initialiser list has fewer values than the array has elements, the remaining elements are value-initialised, which means zero for int. This holds even for a local array, because the array has an initialiser. Only an array with no initialiser at all is left with indeterminate values.",
("out", r"""#include <iostream>
int main(){ int retries[6] = {3, 1}; for (int v : retries) std::cout << v; }""", "310000"))

q("Array initialisation","Easy","C++11+","How many elements does ports have?",
r"""int ports[] = {80, 443, 8080, 8443};""",
"4", ["5, one extra element for a terminator","0, because no size is given","It does not compile without an explicit size"],
"When the size is omitted, the compiler infers it from the number of initialisers, so ports has 4 elements. Only C-style strings initialised from a string literal get an extra element, the null terminator '\\0'; an int array has none.",
("out", r"""#include <iostream>
int main(){ int ports[] = {80, 443, 8080, 8443}; std::cout << sizeof(ports) / sizeof(ports[0]); }""", "4"))

q("Array initialisation","Medium","C++11+","Neither array has an initialiser. What does C++ guarantee about the two values passed to print()?",
r"""int g_counts[4];   // global

void report() {
    int local_counts[4];
    print(g_counts[0], local_counts[0]);
}""",
"g_counts[0] is 0; local_counts[0] has no guaranteed value",
["Both are 0, because all int arrays start zero-initialised","Both are indeterminate until they are explicitly initialised","local_counts[0] is 0 in debug builds, so reading it is safe"],
"Arrays with static storage duration, such as globals, are zero-initialised when they have no initialiser. Local arrays have automatic storage duration and are not initialised, so their elements have no guaranteed value; reading them is undefined behaviour (from C++26, erroneous behaviour: still a bug, but no longer undefined). A local array that happens to show zeros in a test run proves nothing. Write int local_counts[4] = {}; to zero it.",
("out", r"""#include <iostream>
int g_counts[4];
int main(){ std::cout << g_counts[0] << g_counts[3]; }""", "00"))

q("Array initialisation","Easy","C++11+","Which declaration gives a local array of 16 ints that all start at zero?",
"",
"int buffer[16] = {};",
["int buffer[16];","int buffer[16] = 0;","int buffer[] = {};"],
"An empty brace initialiser value-initialises every element, so all 16 ints are zero. int buffer[16]; leaves a local array uninitialised. int buffer[16] = 0; does not compile, because an array needs a brace-enclosed initialiser. int buffer[] = {}; does not declare 16 elements at all: with the size omitted and no initialisers, the array would have zero elements, which standard C++ does not allow.",
[("out", r"""#include <iostream>
int main(){ int buffer[16] = {}; int s = 0; for (int v : buffer) s += v; std::cout << s; }""", "0"),
 ("fail", r"""int main(){ int buffer[16] = 0; (void)buffer; }""", None),
 ("failpedantic", r"""int main(){ int buffer[] = {}; (void)buffer; }""", None)])

q("C-style arrays","Easy","C++11+","This loop is meant to total five exam scores. What is wrong with it?",
r"""int scores[5] = {70, 85, 90, 65, 80};
int total = 0;
for (int i = 0; i <= 5; ++i) {
    total += scores[i];
}""",
"It reads scores[5], past the end, which is undefined behaviour",
["Nothing: total is 390","It skips scores[0], so total is 320","It does not compile, because the loop bound exceeds the array size"],
"Valid indices for a 5-element array are 0 to 4, so the loop condition must be i < 5. With i <= 5 the last iteration reads scores[5], one element past the end. The compiler does not check this, and the read is undefined behaviour: it may add garbage, crash, or appear to work. Built-in arrays do not store their size, so the loop bound is entirely your responsibility.",
("asan", r"""int main(){ int scores[5] = {70, 85, 90, 65, 80}; volatile int total = 0; for (int i = 0; i <= 5; ++i) { total += scores[i]; } return 0; }""", "stack-buffer-overflow"))

q("C-style strings","Easy","C++11+","How many char elements does city contain?",
r"""char city[] = "Paris";""",
"6", ["5","7","It depends on the compiler"],
"Initialising a char array from a string literal copies the characters and the null terminator '\\0' that the compiler appends to every string literal. \"Paris\" has 5 visible characters, so city has 6 elements, and its last element is '\\0'.",
("out", r"""#include <iostream>
int main(){ char city[] = "Paris"; std::cout << sizeof(city) << (city[5] == '\0'); }""", "61"))

q("C-style strings","Medium","C++11+","A developer stores a four-letter product code. What is wrong with this declaration?",
r"""char code[4] = "ABCD";""",
"code is too small: \"ABCD\" needs 5 elements, counting '\\0'",
["Nothing: four letters need four elements","A literal cannot initialise an array of given size","code must be const char, because literals are const"],
"The string literal \"ABCD\" has 5 elements once its null terminator is counted, so a 4-element array cannot hold it, and C++ rejects the declaration (GCC reports that the initializer-string for 'char [4]' is too long). C accepts it and silently drops the terminator, which is a common source of bugs in code ported from C. Declare char code[5] = \"ABCD\";, or let the compiler size it with char code[] = \"ABCD\";. A sized array is fine when it has room for the terminator, and const is not needed because the array holds its own copy of the characters.",
[("fail", r"""int main(){ char code[4] = "ABCD"; (void)code; }""", None),
 ("out", r"""#include <iostream>
int main(){ char code[5] = "ABCD"; char auto_sized[] = "ABCD"; std::cout << code << sizeof(auto_sized); }""", "ABCD5")])

q("C-style strings","Medium","C++11+","What happens when this code runs?",
r"""char status[] = {'O', 'K'};
std::cout << status << '\n';""",
"Undefined behaviour: without '\\0', printing reads past the end",
["It prints OK","It prints O, then K, on separate lines","It does not compile, because a char array needs a string literal"],
"With brace initialisation you must add the null terminator yourself, so status holds only 'O' and 'K'. Printing a char array with std::cout treats it as a C-style string and reads until it finds '\\0', which here lies somewhere beyond the array. The result is undefined: extra garbage characters, a crash, or apparently correct output. Write {'O', 'K', '\\0'} or use the string literal form char status[] = \"OK\";.",
("asan", r"""#include <iostream>
int main(){ char status[] = {'O', 'K'}; std::cout << status << '\n'; }""", "stack-buffer-overflow"))

q("C-style strings","Easy","C++11+","tag is filled in element by element. Which line must be added so that tag can safely be passed to std::strlen?",
r"""char tag[5];
tag[0] = 'N';
tag[1] = 'o';
tag[2] = 'd';
tag[3] = 'e';""",
"tag[4] = '\\0';",
["tag[5] = '\\0';","tag[3] = '\\0';","None: the compiler adds the terminator"],
"Element-wise initialisation never adds a terminator, so you must write '\\0' yourself, right after the last character, at index 4. tag[5] is outside the 5-element array. tag[3] = '\\0' would overwrite the 'e'. Without a terminator, std::strlen keeps reading past the end of the array.",
("out", r"""#include <cstring>
#include <iostream>
int main(){ char tag[5]; tag[0] = 'N'; tag[1] = 'o'; tag[2] = 'd'; tag[3] = 'e'; tag[4] = '\0'; std::cout << std::strlen(tag); }""", "4"))

q("C-style strings","Medium","C++11+","How many elements does msg have, and what does std::strlen(msg) return?",
r"""char msg[32] = "Ready";""",
"32 elements; std::strlen returns 5", ["6 elements; std::strlen returns 5","32 elements; std::strlen returns 6","6 elements; std::strlen returns 6"],
"The size in the declaration fixes the array at 32 elements. The literal fills the first 6 (five letters and '\\0'), and the remaining 26 are zero. std::strlen counts the characters before the first '\\0', so it returns 5, however large the buffer is. Confusing buffer size with string length is a classic bug: a buffer sized with strlen leaves no room for '\\0'.",
("out", r"""#include <cstring>
#include <iostream>
int main(){ char msg[32] = "Ready"; std::cout << std::strlen(msg) << ' ' << sizeof(msg) << ' ' << int(msg[31]); }""", "5 32 0"))

q("C-style strings","Hard","C++11+","text holds a 1 MB C-style string, and process() only reads its argument. What is the performance problem in this loop?",
r"""for (std::size_t i = 0; i < std::strlen(text); ++i) {
    process(text[i]);
}""",
"std::strlen rescans the whole string on every iteration",
["std::strlen counts the terminator, so process() also receives '\\0'","The loop skips the last character of the string","std::strlen returns an int, which overflows for a 1 MB string"],
"std::strlen finds the length by walking the string until it reaches '\\0', so calling it in the loop condition repeats a full scan on every iteration: about a million scans of a million characters. Compute the length once before the loop, as in std::size_t len = std::strlen(text);, or loop until text[i] == '\\0'. An optimiser can sometimes hoist the call, but only when it can prove the string does not change, so do not rely on it.",
None)

q("C-style strings","Medium","C++11+","A developer updates a status buffer later in the code. What happens?",
r"""char status[16];
// ...
status = "ONLINE";""",
"It does not compile: arrays cannot be assigned",
["status now holds ONLINE followed by '\\0'","status now refers to the string literal's memory","It compiles, but status has no null terminator"],
"A char array can be initialised from a string literal only in its declaration, because built-in arrays cannot be assigned. To change a C-style string later you must copy characters into it and keep the terminator, taking care not to overflow the 16-byte buffer. std::string avoids all of this: std::string status; status = \"ONLINE\"; just works.",
("fail", r"""int main(){ char status[16]; status = "ONLINE"; }""", None))

q("C-style strings","Hard","C++11+","Two configuration buffers are initialised from the same text. What is same?",
r"""char expected[] = "enabled";
char actual[]   = "enabled";
bool same = (&expected[0] == &actual[0]);""",
"false: they are two separate arrays at different addresses",
["true, because both arrays hold the same characters","true, because identical literals are stored only once","It depends on whether the compiler merges identical text"],
"Each declaration creates its own array and copies the literal's characters into it, so expected and actual are two distinct objects, and the addresses of their first elements always differ: same is false. Compilers may merge identical literals, but that affects only the literals themselves, never arrays initialised from them. To compare the contents, use std::strcmp(expected, actual) == 0, or store the values in std::string, whose == compares the characters. Writing expected == actual to compare the arrays directly is deprecated in C++20 and ill-formed in C++26.",
[("out", r"""#include <iostream>
int main(){ char expected[] = "enabled"; char actual[] = "enabled"; bool same = (&expected[0] == &actual[0]); std::cout << same; }""", "0"),
 ("warn", r"""bool f(){ char expected[] = "enabled"; char actual[] = "enabled"; return expected == actual; }""", "-Warray-compare", "-std=c++20")])
