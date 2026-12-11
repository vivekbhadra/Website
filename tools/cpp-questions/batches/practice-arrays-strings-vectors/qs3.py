# Part 3: std::string and std::vector.

q("std::string","Easy","C++11+","What does id.length() return?",
r"""std::string id = "node-17";""",
"7", ["8, including the null terminator","6","The capacity of the internal buffer"],
"length() returns the number of characters in the string, here 7. The null terminator that std::string maintains internally is not counted, and length() is unrelated to how much memory the string has allocated. size() returns the same value as length().",
("out", r"""#include <string>
#include <iostream>
int main(){ std::string id = "node-17"; std::cout << id.length() << id.size(); }""", "77"))

q("std::string","Medium","C++11+","header does not contain \"charset\". What is pos, and how should the code test for that?",
r"""std::string header = "Content-Type: text/html";
std::size_t pos = header.find("charset");""",
"pos is std::string::npos; compare it with npos",
["pos is 0; test pos != 0 before using it","pos is -1; test pos >= 0 before using it","pos is an empty string; test pos.empty() first"],
"find returns the index where the substring starts, or the special value std::string::npos when it is not found. Testing against 0 is wrong, because 0 is a valid match position at the start of the string. pos is an unsigned std::size_t, so it is never negative and pos >= 0 is always true. Passing npos to substr as the starting position throws std::out_of_range, and using it with operator[] is undefined behaviour.",
("out", r"""#include <string>
#include <iostream>
int main(){ std::string header = "Content-Type: text/html"; std::size_t pos = header.find("charset"); std::cout << (pos == std::string::npos) << header.find("Content"); }""", "10"))

q("std::string","Medium","C++11+","A log parser splits an ISO timestamp. What are date and time?",
r"""std::string ts = "2026-12-11T09:30";
std::string date = ts.substr(0, 10);
std::string time = ts.substr(11, 5);""",
"date is \"2026-12-11\" and time is \"09:30\"",
["date is \"2026-12-11T\" and time is \"9:30\"","date is \"2026-12-1\" and time is \"T09:3\"","date is \"2026-12-11\" and time is \"T09:3\""],
"substr(pos, len) returns len characters starting at index pos. Indices 0 to 9 hold 2026-12-11, index 10 is the T, and the five characters from index 11 are 09:30. The second argument is a length, not an end position, which is the most common mistake with substr.",
("out", r"""#include <string>
#include <iostream>
int main(){ std::string ts = "2026-12-11T09:30"; std::string date = ts.substr(0, 10); std::string time = ts.substr(11, 5); std::cout << date << '|' << time; }""", "2026-12-11|09:30"))

q("std::string","Medium","C++11+","What does url hold after the call?",
r"""std::string url = "http://example.com";
url.replace(0, 4, "https");""",
"\"https://example.com\"",
["\"https//example.com\"","\"httpshttp://example.com\"","\"http://example.com\", because replace returns a new string"],
"replace(pos, len, str) removes len characters starting at pos and inserts str in their place; the string grows or shrinks as needed. Here the 4 characters http are replaced by the 5 characters https, so the rest of the URL is untouched. replace modifies the string it is called on.",
("out", r"""#include <string>
#include <iostream>
int main(){ std::string url = "http://example.com"; url.replace(0, 4, "https"); std::cout << url; }""", "https://example.com"))

q("std::string","Medium","C++11+","The program must append \"application.log\" to the directory in path. Which approach is safe?",
r"""char path[16] = "/var/log/";""",
"Copy it into a std::string and append there",
["Write the extra characters into path from index 9 onwards","Write path = path + \"application.log\";","Declare a second char[16] array to hold the combined text"],
"The combined text, /var/log/application.log, needs 25 characters including the terminator, so it cannot fit in a 16-byte array, and writing it into path overflows the buffer. path + \"application.log\" does not compile, because + is not defined for two character arrays. std::string allocates the space it needs, so appending cannot overflow: std::string full = path; full += \"application.log\";",
[("fail", r"""int main(){ char path[16] = "/var/log/"; path = path + "application.log"; }""", None),
 ("out", r"""#include <string>
#include <iostream>
int main(){ char path[16] = "/var/log/"; std::string full = path; full += "application.log"; std::cout << full << ' ' << full.size(); }""", "/var/log/application.log 24")])

q("std::string","Medium","C++11+","Which statement comparing char[] and std::string is correct?",
"",
"std::string manages its storage, so appending cannot overflow",
["std::string has no null terminator, so std::cout cannot print it","A char[] grows automatically when longer text is copied into it","std::string keeps its characters in read-only memory, like a literal"],
"A char[] has a fixed size chosen at compile time, and the programmer must keep the text and its terminator within it. std::string allocates and resizes its storage automatically and tracks its length, which removes the most common C-string bugs: buffer overflows and missing terminators. It prints directly with std::cout, and its contents can be modified freely.",
None)

q("std::vector","Easy","C++11+","After these calls, what are ids.size() and ids[1]?",
r"""std::vector<int> ids;
ids.push_back(7);
ids.push_back(3);
ids.push_back(9);""",
"size() is 3 and ids[1] is 3", ["size() is 3 and ids[1] is 7","size() is 2 and ids[1] is 3","size() is 3 and ids[1] is 9"],
"push_back appends each value at the end, so the vector holds 7, 3, 9 in that order, and its size is 3. Indexing starts at 0, so ids[1] is the second element, 3.",
("out", r"""#include <vector>
#include <iostream>
int main(){ std::vector<int> ids; ids.push_back(7); ids.push_back(3); ids.push_back(9); std::cout << ids.size() << ids[1]; }""", "33"))

q("std::vector","Medium","C++11+","What does lines contain after the call?",
r"""std::vector<std::string> lines;
lines.emplace_back(3, '-');""",
"One string, \"---\"", ["One string, \"3-\"","Two elements, 3 and '-'","Nothing: emplace_back accepts only one argument"],
"emplace_back passes its arguments to the element type's constructor and builds the element directly inside the vector. std::string has a constructor taking a count and a character, so the new element is a string of three dashes. push_back(3, '-') would not compile, because push_back takes exactly one value.",
("out", r"""#include <vector>
#include <string>
#include <iostream>
int main(){ std::vector<std::string> lines; lines.emplace_back(3, '-'); std::cout << lines.size() << lines[0]; }""", "1---"))

q("std::vector","Medium","C++11+","An interviewer asks how emplace_back differs from push_back. What is the best answer?",
"",
"emplace_back constructs in place; push_back adds an existing object",
["emplace_back inserts at the front of the vector, and push_back at the back","push_back checks the index against size(), while emplace_back does not","emplace_back never reallocates, so it is always faster than push_back"],
"Both add an element at the end. push_back takes an object that already exists and copies or moves it into the vector, while emplace_back forwards its arguments to the element's constructor so that the element is built directly in the vector's storage, avoiding a temporary. For fundamental types such as int, there is no practical difference. Either function may reallocate when the capacity is exhausted.",
None)

q("std::vector","Medium","C++11+","What does v contain after these operations?",
r"""std::vector<int> v = {4, 8, 15, 16, 23};
v.pop_back();
v.erase(v.begin());
v.erase(v.begin() + 1);""",
"8, 16", ["8, 15","4, 15, 16","15, 16"],
"pop_back removes the last element, leaving 4, 8, 15, 16. erase(v.begin()) removes the first element, leaving 8, 15, 16. v.begin() + 1 now refers to the second element, 15, so the last erase leaves 8, 16. After each erase, the later elements move down to keep the storage contiguous.",
("out", r"""#include <vector>
#include <iostream>
int main(){ std::vector<int> v = {4, 8, 15, 16, 23}; v.pop_back(); v.erase(v.begin()); v.erase(v.begin() + 1); for (int x : v) std::cout << x << ' '; }""", "8 16 "))

q("std::vector","Hard","C++11+","What does the standard say about the last line?",
r"""std::vector<int> v = {1, 2, 3, 4};
int& first = v[0];
v.erase(v.begin());
std::cout << first;""",
"It is undefined behaviour, because erase invalidated the reference first",
["It prints 1, because first still refers to the erased value","It prints 2, guaranteed, because the elements moved down","It does not compile, because erase is not allowed while a reference exists"],
"erase invalidates references, pointers and iterators to the erased element and to every element after it. first referred to the erased element, so using it is undefined behaviour. In practice it often prints 2, because the memory now holds the element that moved down, which makes the bug easy to miss. Read the value you need before erasing, or look the element up again afterwards.",
None)

q("std::vector","Hard","C++11+","v.capacity() is 3 before the push_back call. What is wrong with this code?",
r"""std::vector<int> v = {1, 2, 3};
int& first = v[0];
v.push_back(4);
first = 10;""",
"The reallocation invalidates first, so the write is undefined behaviour",
["Nothing: first still refers to v[0], so v[0] simply becomes 10","push_back throws std::length_error, because the capacity is reached","Nothing: references into a vector stay valid until it is destroyed"],
"When push_back needs more room than the current capacity, the vector allocates a new, larger block, moves the elements into it and frees the old block. Every reference, pointer and iterator into the old block, including first, is then invalid, and writing through it is undefined behaviour. If the final size is known, calling v.reserve() before taking references avoids the reallocation; otherwise, keep an index rather than a reference.",
("asan", r"""#include <vector>
int main(){ std::vector<int> v = {1, 2, 3}; v.shrink_to_fit(); int& first = v[0]; v.push_back(4); first = 10; return 0; }""", "heap-use-after-free"))

q("std::string","Medium","C++11+","A parser extracts the text after \": \" in a log line. What must the code check before calling substr?",
r"""std::string line = "ERROR: disk";
std::size_t pos = line.find(':');
std::string rest = line.substr(pos + 2);""",
"pos != std::string::npos, since the line may have no colon",
["pos != 0, since find returns 0 when nothing matches","pos >= 0, since find returns -1 when nothing matches","Nothing: substr returns \"\" for any position past the end"],
"find returns std::string::npos when the character is not present, so the result must be compared with npos before it is used. npos is the largest std::size_t value, so if a line has no colon, pos + 2 wraps round to 1, and substr(1) silently returns the line minus its first character instead of failing. 0 is a valid match position, and pos is unsigned, so it is never negative. A starting position greater than size() makes substr throw std::out_of_range; it does not return an empty string.",
("out", r"""#include <string>
#include <stdexcept>
#include <iostream>
int main(){ std::string line = "ERROR disk"; std::size_t pos = line.find(':'); std::cout << (pos == std::string::npos) << line.substr(pos + 2) << '|'; try { (void)line.substr(20); } catch (const std::out_of_range&) { std::cout << "thrown"; } }""", "1RROR disk|thrown"))
