"""Additional DAA challenges transcribed from the available unit notes."""


def _scenario(slug, title, context, unit, topic, difficulty, tags, entry_point, signature,
              task, constraints, examples, public_tests, hidden_tests, source_reference,
              complexity, assumptions, hints):
    starter = f"def {entry_point}{signature}:\n    # TODO: Implement the documented DAA approach.\n    pass\n"
    scenario = {
        "slug": slug,
        "scenario_id": slug,
        "title": title,
        "scenario_title": context,
        "scenario_description": context,
        "difficulty": difficulty,
        "category": topic,
        "tags": tags,
        "constraints": constraints,
        "examples": examples,
        "starter_code": {"python": starter},
        "entry_point": entry_point,
        "hints": hints,
        "test_cases": public_tests,
        "hidden_test_cases": hidden_tests,
        "task_description": (
            f"Implement {entry_point}{signature}.\n\n{task}\n\n"
            f"Input: positional arguments shown in the function signature; types and limits are listed above.\n"
            "Output: the value described in the task specification.\n"
            f"Expected complexity from the notes: {complexity}.\n"
            f"Exercise assumptions: {assumptions}"
        ),
    }
    metadata = {
        "unit_number": unit,
        "source_topic": topic,
        "keywords": tags,
        "source_reference": source_reference,
        "source_pdf_filename": source_reference.split(",", 1)[0].rsplit("/", 1)[-1],
        "source_page_reference": source_reference.split(",", 1)[1].strip() if "," in source_reference else "",
        "expected_complexity": complexity,
        "assumptions": assumptions,
        "validation_status": "reference-tested",
    }
    return scenario, metadata


SCENARIOS = []
METADATA = {}
REFERENCE_SOLUTIONS = {}


def _add(scenario, metadata, solution):
    scenario.update(metadata)
    SCENARIOS.append(scenario)
    METADATA[scenario["slug"]] = metadata
    REFERENCE_SOLUTIONS[scenario["slug"]] = {"python": solution}


# Unit I: recursion and divide-and-conquer applications.
_add(*_scenario(
    "recursive-fibonacci-sequence", "Generate the Fibonacci Value", "A telemetry display requests a value from a recursively generated Fibonacci sequence.", 1, "Recursion", "Easy", ["recursion", "fibonacci", "sequence"], "fibonacci_value", "(n)",
    "Return F(n), where F(0)=0, F(1)=1, and F(n)=F(n-1)+F(n-2). Use the direct recursive definition shown in the notes.",
    ["0 <= n <= 30"], [{"input": "n = 10", "output": "55", "explanation": "The sequence begins 0, 1, 1, 2, 3, 5, 8, 13, 21, 34, 55."}],
    [{"name": "Base zero", "input": [0], "expected": 0}, {"name": "Base one", "input": [1], "expected": 1}, {"name": "Sequence example", "input": [10], "expected": 55}],
    [{"name": "Small recursive branch", "input": [6], "expected": 8}],
    "knowledge_base/DAA/DAA UNIT-I.pdf, pp. 19-21, 'Fibonacci Series'", "The notes show the recursive recurrence; they do not state a complexity bound.", "n is non-negative and capped at 30 so direct recursion is practical in the assessment.", ["Use n <= 1 as the base case.", "Make the two recursive calls for n - 1 and n - 2."]),
    "def fibonacci_value(n):\n    if n <= 1:\n        return n\n    return fibonacci_value(n - 1) + fibonacci_value(n - 2)\n")

_add(*_scenario(
    "recursive-climbing-stairs", "Count Ways to Climb the Stairs", "A station kiosk accepts one-step or two-step moves and needs the number of distinct ways to reach the top.", 1, "Recursion", "Easy", ["recursion", "climbing-stairs", "counting"], "climb_stairs", "(n)",
    "Return the number of ordered step sequences totaling n, where each move is 1 or 2 steps. Use the recurrence in the notes.",
    ["0 <= n <= 30"], [{"input": "n = 4", "output": "5", "explanation": "The five sequences are 1+1+1+1, 1+1+2, 1+2+1, 2+1+1, and 2+2."}],
    [{"name": "Two steps", "input": [2], "expected": 2}, {"name": "Four steps", "input": [4], "expected": 5}],
    [{"name": "One step", "input": [1], "expected": 1}, {"name": "Zero steps assumption", "input": [0], "expected": 1}],
    "knowledge_base/DAA/DAA UNIT-I.pdf, pp. 21-23, 'Climbing Stairs'", "The notes give T(n)=T(n-1)+T(n-2) but no closed-form time bound; recursive stack depth is O(n).", "The zero-step case returns one empty sequence; this base-case convention is added for the exercise.", ["Use one way for n=0 and n=1.", "For n>=2, add the counts for n-1 and n-2."]),
    "def climb_stairs(n):\n    if n <= 1:\n        return 1\n    return climb_stairs(n - 1) + climb_stairs(n - 2)\n")

_add(*_scenario(
    "recursive-reverse-string", "Reverse a String Recursively", "A device log viewer reverses a short diagnostic token using the recursive string method in the notes.", 1, "Recursion", "Easy", ["recursion", "strings", "reverse"], "reverse_string", "(text)",
    "Return the characters of text in reverse order. The notes reverse the suffix recursively before appending the first character.",
    ["0 <= len(text) <= 2000"], [{"input": "text = 'OpenAI'", "output": "'IAnepO'", "explanation": "The recursive suffix is reversed before the first character is appended."}],
    [{"name": "Word", "input": ["hello"], "expected": "olleh"}, {"name": "Mixed case", "input": ["OpenAI"], "expected": "IAnepO"}],
    [{"name": "Empty string", "input": [""], "expected": ""}, {"name": "Single character", "input": ["a"], "expected": "a"}],
    "knowledge_base/DAA/DAA UNIT-I.pdf, pp. 23-25, 'Reverse String'", "O(n^2) time for recursive substring/concatenation as analyzed in the notes; recursive stack depth O(n).", "Empty string extends the notes' length-at-most-one base case.", ["Return the string unchanged when its length is at most one.", "Recurse on text[1:] and append text[0]."]),
    "def reverse_string(text):\n    if len(text) <= 1:\n        return text\n    return reverse_string(text[1:]) + text[0]\n")

_add(*_scenario(
    "recursive-happy-number", "Check Whether a Number Is Happy", "A monitoring service repeatedly replaces an integer with the sum of the squares of its digits.", 1, "Recursion", "Easy", ["recursion", "digit-processing", "happy-number"], "is_happy", "(number)",
    "Return True if repeated sum-of-squared-digits reaches 1; return False when the sequence enters the known non-happy cycle.",
    ["1 <= number <= 10^9"], [{"input": "number = 19", "output": "True", "explanation": "19 -> 82 -> 68 -> 100 -> 1."}],
    [{"name": "Happy example", "input": [19], "expected": True}, {"name": "Happy number", "input": [13], "expected": True}],
    [{"name": "Unhappy number", "input": [2], "expected": False}, {"name": "One", "input": [1], "expected": True}],
    "knowledge_base/DAA/DAA UNIT-I.pdf, pp. 26-29, 'Happy Number'", "O(log n) per digit-square transformation as stated in the notes; O(log n) recursive stack as stated there.", "Cycle detection uses 4 as the non-happy cycle representative, consistent with the recursive formulation.", ["Compute the sum of squared decimal digits.", "Stop at 1 or the non-happy cycle; otherwise recurse."]),
    "def is_happy(number):\n    if number == 1:\n        return True\n    if number == 4:\n        return False\n    total = sum(int(digit) ** 2 for digit in str(number))\n    return is_happy(total)\n")

_add(*_scenario(
    "recursive-euclidean-gcd", "Find the Greatest Common Divisor", "A data-import validator reduces two batch sizes to their greatest common divisor with Euclid's recursive algorithm.", 1, "Recursion", "Easy", ["recursion", "gcd", "euclidean-algorithm"], "greatest_common_divisor", "(a, b)",
    "Return gcd(a,b) using gcd(a,b)=gcd(b,a mod b), with gcd(a,0)=a.",
    ["0 <= a, b <= 10^12", "At least one input is positive"], [{"input": "a = 48, b = 18", "output": "6", "explanation": "48 mod 18 = 12, 18 mod 12 = 6, and 12 mod 6 = 0."}],
    [{"name": "Euclidean example", "input": [48, 18], "expected": 6}, {"name": "Common divisor", "input": [63, 21], "expected": 21}],
    [{"name": "Second input zero", "input": [17, 0], "expected": 17}, {"name": "First input zero", "input": [0, 9], "expected": 9}],
    "knowledge_base/DAA/DAA UNIT-I.pdf, pp. 30-32, 'GCD (Greatest Common Divisor)'", "O(log(min(a,b))) time and O(log(min(a,b))) recursive stack, as stated in the notes.", "Inputs are non-negative; zero is handled by Euclid's base case.", ["Stop when b is zero.", "Otherwise recurse with (b, a % b)."]),
    "def greatest_common_divisor(a, b):\n    if b == 0:\n        return a\n    return greatest_common_divisor(b, a % b)\n")

_add(*_scenario(
    "strobogrammatic-numbers-by-length", "Generate Strobogrammatic Numbers", "A display tester generates digit strings that remain valid when rotated 180 degrees.", 1, "Recursion", "Medium", ["recursion", "strobogrammatic", "digit-pairs"], "strobogrammatic_numbers", "(length)",
    "Return all strobogrammatic decimal strings of exactly length. Valid pairs are 00, 11, 69, 88, and 96; a multi-digit result cannot begin with 0. Return results lexicographically.",
    ["0 <= length <= 8"], [{"input": "length = 2", "output": "['11', '69', '88', '96']", "explanation": "The outer pair 00 is excluded because the result would have a leading zero."}],
    [{"name": "Length two", "input": [2], "expected": ["11", "69", "88", "96"]}, {"name": "Length one", "input": [1], "expected": ["0", "1", "8"]}],
    [{"name": "Length zero", "input": [0], "expected": [""]}, {"name": "Length three", "input": [3], "expected": ["101", "111", "181", "609", "619", "689", "808", "818", "888", "906", "916", "986"]}],
    "knowledge_base/DAA/DAA UNIT-I.pdf, pp. 33-34, 'Strobogrammatic number II'", "The notes state O(5^(n/2)) time; output storage is proportional to generated strings.", "Results are lexicographically sorted and leading-zero values are excluded.", ["Use the five rotational digit pairs.", "The center digit for odd lengths can be 0, 1, or 8."]),
    "def strobogrammatic_numbers(length):\n    pairs = [('0', '0'), ('1', '1'), ('6', '9'), ('8', '8'), ('9', '6')]\n    def build(remaining):\n        if remaining == 0:\n            return ['']\n        if remaining == 1:\n            return ['0', '1', '8']\n        values = []\n        for middle in build(remaining - 2):\n            for left, right in pairs:\n                if remaining == length and left == '0':\n                    continue\n                values.append(left + middle + right)\n        return values\n    return sorted(build(length))\n")

_add(*_scenario(
    "quick-sort-in-place", "Sort Telemetry Values with Quick Sort", "A telemetry processor orders sensor readings using the partition-based divide-and-conquer method in the notes.", 1, "Divide and Conquer", "Medium", ["quick-sort", "sorting", "partition", "divide-and-conquer"], "quick_sort", "(values)",
    "Return a sorted copy of values using recursive quick sort and a partition step. Do not call a library sorting function.",
    ["0 <= len(values) <= 2000", "Values are integers"], [{"input": "values = [10, 9, 5, 78, 14]", "output": "[5, 9, 10, 14, 78]", "explanation": "The pivot partitions the values before recursive sorting."}],
    [{"name": "Unsorted values", "input": [[10, 9, 5, 78, 14]], "expected": [5, 9, 10, 14, 78]}, {"name": "Duplicates", "input": [[3, 1, 3, 2]], "expected": [1, 2, 3, 3]}],
    [{"name": "Already sorted", "input": [[-2, 0, 5]], "expected": [-2, 0, 5]}, {"name": "Empty input", "input": [[]], "expected": []}, {"name": "Duplicate-heavy input", "input": [[5] * 1000], "expected": [5] * 1000}],
    "knowledge_base/DAA/DAA UNIT-I.pdf, pp. 40-49, 'Quick sort'", "The notes analyze best/average/worst cases: average O(n log n), worst O(n^2). Stack use depends on partition balance.", "A sorted copy is returned rather than mutating input, while the partition-and-recurse approach is preserved.", ["Partition around a pivot.", "Recursively sort the portions on each side."]),
    "def quick_sort(values):\n    result = values[:]\n    def sort(low, high):\n        if low >= high: return\n        pivot = result[(low + high) // 2]\n        left, right = low, high\n        while left <= right:\n            while result[left] < pivot: left += 1\n            while result[right] > pivot: right -= 1\n            if left <= right:\n                result[left], result[right] = result[right], result[left]\n                left += 1; right -= 1\n        sort(low, right); sort(left, high)\n    sort(0, len(result) - 1)\n    return result\n")

_add(*_scenario(
    "merge-sort-arrays", "Merge Two Halves to Sort a Batch", "A reporting pipeline sorts a batch using the split-sort-merge procedure described in the DAA notes.", 1, "Divide and Conquer", "Medium", ["merge-sort", "sorting", "merge", "divide-and-conquer"], "merge_sort", "(values)",
    "Return a sorted copy of values using recursive merge sort. Split the array, recursively sort both halves, then merge them in order.",
    ["0 <= len(values) <= 100000", "Values are integers"], [{"input": "values = [12, 13, 10, 9, 8]", "output": "[8, 9, 10, 12, 13]", "explanation": "The sorted halves are merged into one sorted sequence."}],
    [{"name": "Odd-length input", "input": [[12, 13, 10, 9, 8]], "expected": [8, 9, 10, 12, 13]}, {"name": "Duplicates", "input": [[4, 2, 4, 1]], "expected": [1, 2, 4, 4]}],
    [{"name": "Empty input", "input": [[]], "expected": []}, {"name": "One value", "input": [[7]], "expected": [7]}],
    "knowledge_base/DAA/DAA UNIT-I.pdf, pp. 50-57, 'Merge Sort'", "O(n log n) time; O(n) auxiliary merge storage follows from the recurrence and merge process in the notes.", "A sorted copy is returned so input is not mutated.", ["Divide until each piece has one value.", "Merge sorted pieces by taking the smaller front value."]),
    "def merge_sort(values):\n    if len(values) < 2:\n        return values[:]\n    middle = len(values) // 2\n    left = merge_sort(values[:middle])\n    right = merge_sort(values[middle:])\n    merged = []\n    i = j = 0\n    while i < len(left) and j < len(right):\n        if left[i] <= right[j]:\n            merged.append(left[i]); i += 1\n        else:\n            merged.append(right[j]); j += 1\n    return merged + left[i:] + right[j:]\n")

_add(*_scenario(
    "divide-conquer-power", "Calculate a Power by Repeated Halving", "A numeric service computes signed integer powers without multiplying once per exponent step.", 1, "Divide and Conquer", "Medium", ["divide-and-conquer", "recursion", "power", "fast-exponentiation"], "calculate_power", "(base, exponent)",
    "Return base raised to exponent using the divide-and-conquer recurrence in the notes. Support negative exponents and exponent zero.",
    ["base is a non-zero integer", "-30 <= exponent <= 30"], [{"input": "base = -2, exponent = -3", "output": "-0.125", "explanation": "A negative exponent returns the reciprocal of the positive power."}],
    [{"name": "Positive exponent", "input": [-2, 10], "expected": 1024}, {"name": "Negative exponent", "input": [-2, -3], "expected": -0.125}],
    [{"name": "Zero exponent", "input": [5, 0], "expected": 1}, {"name": "Negative even exponent", "input": [-3, -4], "expected": 1 / 81}],
    "knowledge_base/DAA/DAA UNIT-I.pdf, pp. 61-63, 'Calculate pow(x,n)'", "O(log |n|) time and O(log |n|) recursive stack, as stated in the notes.", "Base zero is excluded for negative exponents because its reciprocal is undefined.", ["Recursively compute the half exponent.", "Square for even n; multiply or divide by base for odd n."]),
    "def calculate_power(base, exponent):\n    if exponent == 0:\n        return 1\n    half = calculate_power(base, exponent // 2 if exponent > 0 else -((-exponent) // 2))\n    if exponent % 2 == 0:\n        return half * half\n    if exponent > 0:\n        return base * half * half\n    return (half * half) / base\n")


# Unit II: binary-search applications and greedy optimization/graph algorithms.
_add(*_scenario(
    "median-two-sorted-arrays", "Find the Median of Two Sorted Feeds", "Two independently sorted sensor feeds must be combined logically without fully merging their records.", 2, "Binary Search", "Hard", ["binary-search", "median", "sorted-arrays", "partition"], "median_two_sorted_arrays", "(first, second)",
    "Return the median of two non-empty sorted arrays. Use a binary-search partition on the shorter array; do not merge the arrays.",
    ["Both arrays are sorted in non-decreasing order", "Combined length is positive", "Each array length <= 100000"], [{"input": "first = [1, 4], second = [2, 3]", "output": "2.5", "explanation": "The combined sorted order is [1, 2, 3, 4]."}],
    [{"name": "Even total length", "input": [[1, 4], [2, 3]], "expected": 2.5}, {"name": "Odd total length", "input": [[1, 3], [2]], "expected": 2}],
    [{"name": "Uneven lengths", "input": [[1], [2, 3, 4, 5, 6]], "expected": 3.5}, {"name": "Duplicates", "input": [[1, 2], [2, 2]], "expected": 2}],
    "knowledge_base/DAA/UNIT-II_DAA.pdf, pp. 8-15, 'Median of two sorted arrays'", "O(log(m+n)) overall runtime is stated in the notes.", "Inputs are non-empty; both arrays empty is excluded.", ["Binary search the shorter array's partition.", "The left partition must contain half the values and satisfy both cross-boundary order checks."]),
    "def median_two_sorted_arrays(first, second):\n    if len(first) > len(second):\n        first, second = second, first\n    m, n = len(first), len(second)\n    low, high = 0, m\n    half = (m + n + 1) // 2\n    while low <= high:\n        i = (low + high) // 2\n        j = half - i\n        left_a = float('-inf') if i == 0 else first[i - 1]\n        right_a = float('inf') if i == m else first[i]\n        left_b = float('-inf') if j == 0 else second[j - 1]\n        right_b = float('inf') if j == n else second[j]\n        if left_a <= right_b and left_b <= right_a:\n            if (m + n) % 2:\n                return max(left_a, left_b)\n            return (max(left_a, left_b) + min(right_a, right_b)) / 2\n        if left_a > right_b:\n            high = i - 1\n        else:\n            low = i + 1\n    return 0\n")

_add(*_scenario(
    "smallest-common-element-rows", "Find the Smallest Value Shared by Every Row", "A sensor matrix stores each station's readings in sorted order; find the first reading common to all stations.", 2, "Binary Search", "Medium", ["binary-search", "matrix", "sorted-rows", "intersection"], "smallest_common_element", "(matrix)",
    "Return the smallest value present in every row of a matrix whose rows are sorted in increasing order, or -1 when none is shared.",
    ["1 <= row count <= 1000", "Rows are non-empty, equal length, and sorted"], [{"input": "matrix = [[1,2,3,4,5],[2,4,5,8,10],[3,5,7,9,11],[1,3,5,7,9]]", "output": "5", "explanation": "5 is the smallest value present in all four rows."}],
    [{"name": "Common smallest value", "input": [[[1, 2, 3, 4, 5], [2, 4, 5, 8, 10], [3, 5, 7, 9, 11], [1, 3, 5, 7, 9]],], "expected": 5}, {"name": "Only one row", "input": [[[4, 6, 8]],], "expected": 4}],
    [{"name": "No common element", "input": [[[1, 2], [3, 4]]], "expected": -1}],
    "knowledge_base/DAA/UNIT-II_DAA.pdf, pp. 19-21, 'Find Smallest Common Element in All Rows'", "The notes specify binary search in each remaining row; no aggregate complexity is stated.", "Rows are equal width to match the matrix formulation shown in the notes.", ["Try candidates in ascending order from the first row.", "Binary-search each other row and return the first candidate found everywhere."]),
    "def smallest_common_element(matrix):\n    if not matrix:\n        return -1\n    for candidate in matrix[0]:\n        if all(_contains(row, candidate) for row in matrix[1:]):\n            return candidate\n    return -1\n\ndef _contains(values, target):\n    low, high = 0, len(values) - 1\n    while low <= high:\n        middle = (low + high) // 2\n        if values[middle] == target:\n            return True\n        if values[middle] < target:\n            low = middle + 1\n        else:\n            high = middle - 1\n    return False\n")

_add(*_scenario(
    "longest-common-prefix-divide-conquer", "Find a Shared Prefix Across Names", "A registry groups identifiers by their longest common starting substring using divide and conquer.", 2, "Divide and Conquer", "Medium", ["divide-and-conquer", "strings", "longest-common-prefix"], "longest_common_prefix", "(strings)",
    "Return the longest prefix shared by every string. Recursively compute the prefix of each half and merge the two prefixes character by character.",
    ["1 <= len(strings) <= 10000", "Strings contain lowercase English letters"], [{"input": "strings = ['abcdefgh', 'abcefgh']", "output": "'abc'", "explanation": "The strings agree on their first three characters."}],
    [{"name": "Two strings", "input": [["abcdefgh", "abcefgh"]], "expected": "abc"}, {"name": "Three strings", "input": [["abcdefgh", "aefghijk", "abcefgh"]], "expected": "a"}],
    [{"name": "No shared first character", "input": [["dog", "racecar"]], "expected": ""}, {"name": "Single string", "input": [["alone"]], "expected": "alone"}],
    "knowledge_base/DAA/UNIT-II_DAA.pdf, pp. 22-25, 'Longest Common Prefix'", "O(N*M) time and O(log N) recursion stack for the divide-and-conquer solution, as stated in the notes.", "An empty list returns an empty prefix as an exercise extension.", ["Divide the string array into two halves.", "Compare the returned prefixes until their characters differ."]),
    "def longest_common_prefix(strings):\n    if not strings:\n        return ''\n    def solve(left, right):\n        if left == right:\n            return strings[left]\n        middle = (left + right) // 2\n        first = solve(left, middle)\n        second = solve(middle + 1, right)\n        limit = min(len(first), len(second))\n        index = 0\n        while index < limit and first[index] == second[index]:\n            index += 1\n        return first[:index]\n    return solve(0, len(strings) - 1)\n")

_add(*_scenario(
    "minimum-product-subset", "Choose a Subset with Minimum Product", "A batch selector chooses a non-empty subset of signed adjustment factors with the smallest possible product.", 2, "Greedy Method", "Medium", ["greedy", "subset", "minimum-product", "arrays"], "minimum_subset_product", "(values)",
    "Return the minimum product obtainable from a non-empty subset. Use the sign/zero cases in the notes: choose an odd number of negatives when possible and discard the negative closest to zero when the negative count is even.",
    ["1 <= len(values) <= 100000", "Values are integers; zero behavior is an exercise extension"], [{"input": "values = [-1, -1, -2, 4, 3]", "output": "-24", "explanation": "The three negative values yield a negative product; including positives makes its magnitude larger."}],
    [{"name": "Odd negative count", "input": [[-1, -1, -2, 4, 3]], "expected": -24}, {"name": "Even negative count", "input": [[-1, -1, -2, 4, 3, 5]], "expected": -120}],
    [{"name": "Only positive values", "input": [[2, 3, 4]], "expected": 2}, {"name": "Single value", "input": [[-7]], "expected": -7}],
    "knowledge_base/DAA/UNIT-II_DAA.pdf, pp. 32-34, 'Minimum product subset of an array'", "O(n) time and O(1) auxiliary space, as stated in the notes.", "If no negative exists, the minimum positive value is returned; zero is treated as a valid subset value.", ["Track negative count, zero count, product, and the negative closest to zero.", "If the negative count is even, divide out that one negative unless zero determines the answer."]),
    "def minimum_subset_product(values):\n    if not values:\n        return 0\n    negatives = [value for value in values if value < 0]\n    if not negatives:\n        return 0 if 0 in values else min(values)\n    product = 1\n    for value in values:\n        if value != 0:\n            product *= value\n    if len(negatives) % 2 == 0:\n        product //= max(negatives)\n    return product\n")

_add(*_scenario(
    "stock-best-single-transaction", "Maximize Profit with One Stock Trade", "A trading report may select one buy day followed by one sell day and seeks the maximum positive gain.", 2, "Greedy Method", "Easy", ["greedy", "stock-profit", "single-transaction", "arrays"], "max_single_trade_profit", "(prices)",
    "Return the maximum profit from at most one buy and one later sell. Return 0 when no profitable trade exists.",
    ["0 <= len(prices) <= 100000", "Prices are non-negative integers"], [{"input": "prices = [7,1,5,3,6,4]", "output": "5", "explanation": "Buy at 1 and sell later at 6."}],
    [{"name": "Profitable trade", "input": [[7, 1, 5, 3, 6, 4]], "expected": 5}, {"name": "No profitable trade", "input": [[7, 6, 4, 3, 1]], "expected": 0}],
    [{"name": "Increasing prices", "input": [[1, 2, 3, 4, 5]], "expected": 4}, {"name": "One day", "input": [[8]], "expected": 0}],
    "knowledge_base/DAA/UNIT-II_DAA.pdf, pp. 35-36, 'Best Time to Buy and Sell Stock, Type I'", "O(N) time and O(1) auxiliary space, as stated in the notes.", "At most one transaction is allowed; same-day buy/sell yields zero profit.", ["Track the minimum price observed so far.", "Compare each current price against that minimum."]),
    "def max_single_trade_profit(prices):\n    minimum = float('inf')\n    best = 0\n    for price in prices:\n        minimum = min(minimum, price)\n        best = max(best, price - minimum)\n    return best\n")

_add(*_scenario(
    "stock-best-unlimited-transactions", "Maximize Profit with Repeated Trades", "A market simulator permits multiple non-overlapping buy/sell transactions and sums positive upward movements.", 2, "Greedy Method", "Easy", ["greedy", "stock-profit", "multiple-transactions"], "max_repeated_trade_profit", "(prices)",
    "Return the maximum profit when any number of transactions are allowed, but a new purchase can occur only after the prior sale.",
    ["0 <= len(prices) <= 100000", "Prices are non-negative integers"], [{"input": "prices = [7,1,5,3,6,4]", "output": "7", "explanation": "Profit is (5-1)+(6-3)=7."}],
    [{"name": "Two profitable rises", "input": [[7, 1, 5, 3, 6, 4]], "expected": 7}, {"name": "Increasing prices", "input": [[1, 2, 3, 4, 5]], "expected": 4}],
    [{"name": "Decreasing prices", "input": [[7, 6, 4, 3, 1]], "expected": 0}, {"name": "Empty prices", "input": [[]], "expected": 0}],
    "knowledge_base/DAA/UNIT-II_DAA.pdf, pp. 37-38, 'Best Time to Buy and Sell Stock, Type II'", "No complexity bound is printed on the Type II pages; the notes' adjacent-price greedy implementation is linear.", "Unlimited transactions are allowed, with one share held at most; this is the second stock variant in the notes.", ["Add every positive difference between consecutive days."]),
    "def max_repeated_trade_profit(prices):\n    return sum(max(0, prices[index] - prices[index - 1]) for index in range(1, len(prices)))\n")

_add(*_scenario(
    "prim-minimum-spanning-tree", "Connect Sites with Prim's Algorithm", "A utility planner grows a low-cost network from a starting site, adding the cheapest edge leaving the current tree.", 2, "Minimum Spanning Tree", "Medium", ["prim", "minimum-spanning-tree", "greedy", "weighted-graph"], "prim_mst_cost", "(vertex_count, edges)",
    "Each undirected edge is [u,v,cost], vertices are numbered from 0. Return minimum spanning tree cost using Prim's algorithm; return -1 if no spanning tree exists.",
    ["1 <= vertex_count <= 1000", "Edge costs are integers"], [{"input": "vertex_count = 4, edges = [[0,1,1],[1,2,2],[2,3,3],[0,3,10]]", "output": "6", "explanation": "Three minimum connections join all four vertices."}],
    [{"name": "Connected graph", "input": [4, [[0, 1, 1], [1, 2, 2], [2, 3, 3], [0, 3, 10]]], "expected": 6}],
    [{"name": "Disconnected graph", "input": [3, [[0, 1, 2]]], "expected": -1}, {"name": "Single vertex", "input": [1, []], "expected": 0}],
    "knowledge_base/DAA/UNIT-II_DAA.pdf, pp. 54-58, 'Prim's Algorithm'", "O(V^2) with adjacency matrix/simple search or O(E log V) with min-heap/adjacency list, as stated in the notes.", "Return total cost only; disconnected graphs return -1 as an exercise convention.", ["Start from vertex 0.", "Repeatedly select the minimum-cost edge crossing into an unvisited vertex."]),
    "def prim_mst_cost(vertex_count, edges):\n    if vertex_count == 1:\n        return 0\n    graph = [[] for _ in range(vertex_count)]\n    for first, second, weight in edges:\n        graph[first].append((weight, second)); graph[second].append((weight, first))\n    visited = {0}\n    best = [float('inf')] * vertex_count\n    for weight, neighbor in graph[0]:\n        best[neighbor] = min(best[neighbor], weight)\n    total = 0\n    while len(visited) < vertex_count:\n        weight, vertex = min((best[v], v) for v in range(vertex_count) if v not in visited)\n        if weight == float('inf'):\n            return -1\n        total += weight; visited.add(vertex)\n        for edge_weight, neighbor in graph[vertex]:\n            if neighbor not in visited:\n                best[neighbor] = min(best[neighbor], edge_weight)\n    return total\n")


# Unit III: graph traversal, grid/tree applications, and backtracking.
_add(*_scenario(
    "breadth-first-graph-traversal", "Traverse a Network by Levels", "A device network monitor visits reachable nodes level by level from a selected source using a queue.", 3, "Breadth-First Search", "Easy", ["bfs", "graph", "queue", "traversal"], "breadth_first_traversal", "(adjacency, source)",
    "Return the BFS visit order reachable from source. adjacency is a list of neighbor lists; visit neighbors in listed order.",
    ["1 <= vertex count <= 100000", "The graph is undirected and uses vertices 0 through V-1"], [{"input": "adjacency = [[1,2],[0,3],[0,3],[1,2]], source = 0", "output": "[0,1,2,3]", "explanation": "Vertices are visited by increasing distance from source."}],
    [{"name": "Connected graph", "input": [[[1, 2], [0, 3], [0, 3], [1, 2]], 0], "expected": [0, 1, 2, 3]}, {"name": "Single vertex", "input": [[[]], 0], "expected": [0]}],
    [{"name": "Disconnected component omitted", "input": [[[1], [0], [3], [2]], 0], "expected": [0, 1]}],
    "knowledge_base/DAA/DAA UNIT-III.pdf, pp. 2-12, 'Breadth-First Search or BFS Algorithm'", "O(V+E) time and O(V) auxiliary queue/visited space, as stated in the notes.", "Only vertices reachable from source are returned; neighbor order is the input order for deterministic output.", ["Use a queue and mark vertices visited when enqueued.", "Process each vertex once and append its unvisited neighbors."]),
    "def breadth_first_traversal(adjacency, source):\n    visited = {source}\n    queue = [source]\n    order = []\n    index = 0\n    while index < len(queue):\n        vertex = queue[index]; index += 1\n        order.append(vertex)\n        for neighbor in adjacency[vertex]:\n            if neighbor not in visited:\n                visited.add(neighbor); queue.append(neighbor)\n    return order\n")

_add(*_scenario(
    "depth-first-graph-traversal", "Explore a Network Depth First", "A topology checker follows one branch before backtracking to unexplored neighbors.", 3, "Depth-First Search", "Easy", ["dfs", "graph", "recursion", "traversal"], "depth_first_traversal", "(adjacency, source)",
    "Return the recursive DFS visit order reachable from source. adjacency is a list of neighbor lists; visit neighbors in listed order.",
    ["1 <= vertex count <= 100000", "The graph is undirected and uses vertices 0 through V-1"], [{"input": "adjacency = [[1,2],[0,3],[0,3],[1,2]], source = 0", "output": "[0,1,3,2]", "explanation": "DFS follows the first neighbor recursively before returning to the next branch."}],
    [{"name": "Connected graph", "input": [[[1, 2], [0, 3], [0, 3], [1, 2]], 0], "expected": [0, 1, 3, 2]}, {"name": "Single vertex", "input": [[[]], 0], "expected": [0]}],
    [{"name": "Disconnected component omitted", "input": [[[1], [0], [3], [2]], 0], "expected": [0, 1]}],
    "knowledge_base/DAA/DAA UNIT-III.pdf, pp. 37-43, 'Depth First Search'", "O(V+E) time and O(V) maximum stack space, as stated in the notes.", "Only the source-connected component is returned; adjacency order determines traversal.", ["Mark a vertex before recursively exploring its neighbors.", "Skip neighbors already visited."]),
    "def depth_first_traversal(adjacency, source):\n    visited = set()\n    order = []\n    def visit(vertex):\n        visited.add(vertex); order.append(vertex)\n        for neighbor in adjacency[vertex]:\n            if neighbor not in visited:\n                visit(neighbor)\n    visit(source)\n    return order\n")

_add(*_scenario(
    "maximum-area-island", "Measure the Largest Connected Island", "A land-use map records cells as water or land and needs the size of its largest four-directionally connected island.", 3, "Breadth-First Search", "Medium", ["bfs", "grid", "island", "connected-components"], "maximum_island_area", "(grid)",
    "Return the maximum number of connected 1-cells in a binary grid, using four-directional adjacency. Return 0 when there is no land.",
    ["1 <= rows, columns <= 100", "grid values are 0 or 1"], [{"input": "grid = [[0,1,0],[1,1,1],[0,1,0]]", "output": "5", "explanation": "All five land cells are connected through horizontal or vertical neighbors."}],
    [{"name": "Single island", "input": [[[0, 1, 0], [1, 1, 1], [0, 1, 0]],], "expected": 5}, {"name": "No land", "input": [[[0, 0], [0, 0]],], "expected": 0}],
    [{"name": "Separate islands", "input": [[[1, 0, 1], [0, 0, 0], [1, 1, 0]],], "expected": 2}],
    "knowledge_base/DAA/DAA UNIT-III.pdf, pp. 25-28, 'Max Area of Island'", "The notes analyze traversal as O(m*n) time and O(m*n) space for grid traversal.", "Connectivity is four-directional, as in the source problem formulation.", ["Start a BFS from each unvisited land cell.", "Count cells in that component and retain the largest count."]),
    "def maximum_island_area(grid):\n    rows, columns = len(grid), len(grid[0]) if grid else 0\n    visited = set(); largest = 0\n    for row in range(rows):\n        for column in range(columns):\n            if grid[row][column] != 1 or (row, column) in visited: continue\n            queue = [(row, column)]; visited.add((row, column)); index = 0; area = 0\n            while index < len(queue):\n                r, c = queue[index]; index += 1; area += 1\n                for nr, nc in ((r-1,c),(r+1,c),(r,c-1),(r,c+1)):\n                    if 0 <= nr < rows and 0 <= nc < columns and grid[nr][nc] == 1 and (nr,nc) not in visited:\n                        visited.add((nr,nc)); queue.append((nr,nc))\n            largest = max(largest, area)\n    return largest\n")

_add(*_scenario(
    "count-distinct-island-shapes", "Count Distinct Island Shapes", "A map archive counts landmasses with different shapes while treating translated copies as the same shape.", 3, "Breadth-First Search", "Medium", ["bfs", "grid", "islands", "shape-normalization"], "count_distinct_islands", "(grid)",
    "Return the number of distinct four-directionally connected island shapes. Two islands match when one is a translation of the other; rotations and reflections are not normalized.",
    ["1 <= rows, columns <= 100", "grid values are 0 or 1"], [{"input": "grid = [[1,1,0,1,1],[1,0,0,0,0],[0,0,0,0,1],[1,1,0,1,1]]", "output": "3", "explanation": "There are three shapes: an L, a two-cell line, and a single cell."}],
    [{"name": "Translated duplicates", "input": [[[1, 1, 0, 1, 1], [1, 0, 0, 0, 0], [0, 0, 0, 0, 1], [1, 1, 0, 1, 1]],], "expected": 3}, {"name": "All water", "input": [[[0, 0], [0, 0]],], "expected": 0}],
    [{"name": "Translated single cells", "input": [[[1, 0, 1]],], "expected": 1}],
    "knowledge_base/DAA/DAA UNIT-III.pdf, pp. 29-32, 'Number of Distinct Islands'", "O(n*m) time and O(n*m) space, as stated in the notes.", "Only translations are treated as equivalent, matching the source coordinate-offset method.", ["Record each island cell relative to its start cell.", "Store the relative-coordinate sequence as a shape signature."]),
    "def count_distinct_islands(grid):\n    rows, columns = len(grid), len(grid[0]) if grid else 0\n    visited = set(); shapes = set()\n    for row in range(rows):\n        for column in range(columns):\n            if grid[row][column] != 1 or (row, column) in visited: continue\n            queue = [(row, column)]; visited.add((row, column)); index = 0; shape = []\n            while index < len(queue):\n                r, c = queue[index]; index += 1; shape.append((r-row, c-column))\n                for nr, nc in ((r-1,c),(r+1,c),(r,c-1),(r,c+1)):\n                    if 0 <= nr < rows and 0 <= nc < columns and grid[nr][nc] == 1 and (nr,nc) not in visited:\n                        visited.add((nr,nc)); queue.append((nr,nc))\n            shapes.add(tuple(sorted(shape)))\n    return len(shapes)\n")

_add(*_scenario(
    "lonely-binary-tree-nodes", "Find Lonely Nodes in a Binary Tree", "A tree inspector reports each child whose parent has no other child.", 3, "Breadth-First Search", "Easy", ["bfs", "binary-tree", "lonely-nodes"], "lonely_nodes", "(level_order)",
    "The binary tree is encoded in level order with null for missing children. Return values whose parent has exactly one child, in level-order traversal order.",
    ["0 <= number of encoded positions <= 10000"], [{"input": "level_order = [1,2,3,null,4]", "output": "[4]", "explanation": "Node 2 has only one child, node 4."}],
    [{"name": "One lonely node", "input": [[1, 2, 3, None, 4]], "expected": [4]}, {"name": "Root only", "input": [[7]], "expected": []}],
    [{"name": "Empty tree", "input": [[]], "expected": []}, {"name": "Two lonely nodes", "input": [[1, 2, 3, 4, None, None, 5]], "expected": [4, 5]}, {"name": "Sparse right branch", "input": [[1, None, 2, 3]], "expected": [2, 3]}],
    "knowledge_base/DAA/DAA UNIT-III.pdf, pp. 21-24, 'Find All The Lonely Nodes'", "The notes present level-order BFS; no explicit complexity bound is printed for this application.", "Tree input uses compact level-order serialization; output is BFS order though the notes allow any order.", ["Process each node and inspect whether exactly one child exists.", "Enqueue present children for level-order traversal."]),
    "def lonely_nodes(level_order):\n    nodes = _make_nodes(level_order)\n    if not nodes or nodes[0] is None: return []\n    result = []; queue = [nodes[0]]; head = 0\n    while head < len(queue):\n        node = queue[head]; head += 1\n        left, right = node[1], node[2]\n        if (left is None) != (right is None): result.append(left[0] if left is not None else right[0])\n        if left is not None: queue.append(left)\n        if right is not None: queue.append(right)\n    return result\n\ndef _make_nodes(values):\n    if not values: return []\n    if values[0] is None: return [None]\n    root = [values[0], None, None]; queue = [root]; cursor = 0; position = 1\n    while cursor < len(queue) and position < len(values):\n        node = queue[cursor]; cursor += 1\n        for slot in (1, 2):\n            if position >= len(values): break\n            value = values[position]; position += 1\n            if value is not None:\n                child = [value, None, None]; node[slot] = child; queue.append(child)\n    return [root]\n")

_add(*_scenario(
    "symmetric-binary-tree", "Check Whether a Tree Is Symmetric", "A hierarchy validator checks whether the left and right subtrees mirror each other around the root.", 3, "Binary Trees", "Easy", ["binary-tree", "recursion", "symmetry"], "is_symmetric_tree", "(level_order)",
    "The binary tree is encoded in level order with null for absent nodes. Return whether it is a mirror of itself.",
    ["0 <= number of encoded positions <= 10000"], [{"input": "level_order = [1,2,2,3,4,4,3]", "output": "True", "explanation": "Corresponding left/right values match in mirrored positions."}],
    [{"name": "Symmetric tree", "input": [[1, 2, 2, 3, 4, 4, 3]], "expected": True}, {"name": "Asymmetric values", "input": [[1, 2, 2, 3, 4, 4, 5]], "expected": False}],
    [{"name": "Missing mirrored child", "input": [[1, 2, 2, None, 3, None, 3]], "expected": False}, {"name": "Empty tree", "input": [[]], "expected": True}, {"name": "Sparse right branch", "input": [[1, None, 2, 3]], "expected": False}],
    "knowledge_base/DAA/DAA UNIT-III.pdf, pp. 64-69, 'Symmetric Tree'", "O(N) time and O(N) worst-case space, as stated in the notes.", "Tree input is level-order values with null placeholders.", ["Compare mirrored node pairs.", "Compare left-left with right-right and left-right with right-left."]),
    "def is_symmetric_tree(level_order):\n    nodes = _make_nodes(level_order)\n    def mirror(left, right):\n        if left is None or right is None: return left is right\n        return left[0] == right[0] and mirror(left[1], right[2]) and mirror(left[2], right[1])\n    if not nodes or nodes[0] is None: return True\n    return mirror(nodes[0][1], nodes[0][2])\n\ndef _make_nodes(values):\n    if not values: return []\n    if values[0] is None: return [None]\n    root = [values[0], None, None]; queue = [root]; cursor = 0; position = 1\n    while cursor < len(queue) and position < len(values):\n        node = queue[cursor]; cursor += 1\n        for slot in (1, 2):\n            if position >= len(values): break\n            value = values[position]; position += 1\n            if value is not None:\n                child = [value, None, None]; node[slot] = child; queue.append(child)\n    return [root]\n")

_add(*_scenario(
    "balanced-binary-tree", "Check Whether a Binary Tree Is Height-Balanced", "A service validates that every subtree differs in height by at most one.", 3, "Binary Trees", "Medium", ["binary-tree", "recursion", "height-balance"], "is_height_balanced", "(level_order)",
    "The binary tree is encoded in level order with null for absent nodes. Return True when every node's left/right subtree heights differ by at most one.",
    ["0 <= number of encoded positions <= 10000"], [{"input": "level_order = [3,9,20,null,null,15,7]", "output": "True", "explanation": "Every node's subtree height difference is at most one."}],
    [{"name": "Balanced tree", "input": [[3, 9, 20, None, None, 15, 7]], "expected": True}, {"name": "Empty tree", "input": [[]], "expected": True}],
    [{"name": "Unbalanced chain", "input": [[1, 2, None, 3]], "expected": False}, {"name": "Sparse right branch", "input": [[1, None, 2, 3]], "expected": False}],
    "knowledge_base/DAA/DAA UNIT-III.pdf, pp. 70-76, 'Balanced Binary Tree'", "The optimized single-pass method is O(N) time and O(H) recursive stack, as stated on p. 73.", "Uses the notes' optimized height-returning approach instead of the earlier O(N^2) repeated-height method.", ["Return height from a balanced subtree.", "Propagate a sentinel when a subtree is unbalanced."]),
    "def is_height_balanced(level_order):\n    nodes = _make_nodes(level_order)\n    def height(node):\n        if node is None: return 0\n        left = height(node[1])\n        if left < 0: return -1\n        right = height(node[2])\n        if right < 0 or abs(left-right) > 1: return -1\n        return max(left, right) + 1\n    return not nodes or nodes[0] is None or height(nodes[0]) >= 0\n\ndef _make_nodes(values):\n    if not values: return []\n    if values[0] is None: return [None]\n    root = [values[0], None, None]; queue = [root]; cursor = 0; position = 1\n    while cursor < len(queue) and position < len(values):\n        node = queue[cursor]; cursor += 1\n        for slot in (1, 2):\n            if position >= len(values): break\n            value = values[position]; position += 1\n            if value is not None:\n                child = [value, None, None]; node[slot] = child; queue.append(child)\n    return [root]\n")

_add(*_scenario(
    "binary-tree-level-averages", "Calculate the Average at Each Tree Level", "A dashboard summarizes the average node value at each level of a binary hierarchy.", 3, "Breadth-First Search", "Easy", ["binary-tree", "bfs", "level-order", "averages"], "average_levels", "(level_order)",
    "Given a binary tree in level order with null placeholders, return a list of the average node value at each level.",
    ["0 <= number of encoded positions <= 10000", "Node values are integers"], [{"input": "level_order = [3,9,20,null,null,15,7]", "output": "[3.0,14.5,11.0]", "explanation": "Level sums and counts are (3,1), (29,2), and (22,2)."}],
    [{"name": "Three levels", "input": [[3, 9, 20, None, None, 15, 7]], "expected": [3.0, 14.5, 11.0]}, {"name": "Single node", "input": [[5]], "expected": [5.0]}],
    [{"name": "Empty tree", "input": [[]], "expected": []}, {"name": "Sparse right branch", "input": [[1, None, 2, 3]], "expected": [1.0, 2.0, 3.0]}],
    "knowledge_base/DAA/DAA UNIT-III.pdf, pp. 78-80, 'Average of Levels in Binary Tree'", "O(n) time and O(n) queue space, as stated in the notes.", "Empty input returns an empty list; serialization uses null for missing nodes.", ["Process the queue one level at a time.", "Divide the level sum by the number of nodes at that level."]),
    "def average_levels(level_order):\n    nodes = _make_nodes(level_order)\n    if not nodes or nodes[0] is None: return []\n    queue = [nodes[0]]; result = []\n    while queue:\n        current, queue = queue, []\n        result.append(sum(node[0] for node in current) / len(current))\n        for node in current:\n            if node[1] is not None: queue.append(node[1])\n            if node[2] is not None: queue.append(node[2])\n    return result\n\ndef _make_nodes(values):\n    if not values: return []\n    if values[0] is None: return [None]\n    root = [values[0], None, None]; queue = [root]; cursor = 0; position = 1\n    while cursor < len(queue) and position < len(values):\n        node = queue[cursor]; cursor += 1\n        for slot in (1, 2):\n            if position >= len(values): break\n            value = values[position]; position += 1\n            if value is not None:\n                child = [value, None, None]; node[slot] = child; queue.append(child)\n    return [root]\n")

_add(*_scenario(
    "largest-value-each-tree-row", "Find the Largest Value in Each Tree Row", "A monitoring hierarchy reports the largest node value at each depth.", 3, "Breadth-First Search", "Easy", ["binary-tree", "bfs", "level-order", "maximum"], "largest_value_each_row", "(level_order)",
    "Given a binary tree in level order with null placeholders, return the maximum value at each level.",
    ["0 <= number of encoded positions <= 10000", "Node values are integers"], [{"input": "level_order = [1,3,2,5,3,null,9]", "output": "[1,3,9]", "explanation": "The largest values at levels 0, 1, and 2 are 1, 3, and 9."}],
    [{"name": "Three levels", "input": [[1, 3, 2, 5, 3, None, 9]], "expected": [1, 3, 9]}, {"name": "Negative values", "input": [[-1, -2, -3]], "expected": [-1, -2]}],
    [{"name": "Empty tree", "input": [[]], "expected": []}, {"name": "Sparse right branch", "input": [[1, None, 2, 3]], "expected": [1, 2, 3]}],
    "knowledge_base/DAA/DAA UNIT-III.pdf, pp. 81-85, 'Find Largest Value in Each Tree Row'", "O(n) time and O(n) space, as stated on p. 82.", "Result values are returned in level order; input uses null placeholders.", ["Traverse one level with BFS.", "Track the maximum for the current level."]),
    "def largest_value_each_row(level_order):\n    nodes = _make_nodes(level_order)\n    if not nodes or nodes[0] is None: return []\n    queue = [nodes[0]]; result = []\n    while queue:\n        current, queue = queue, []\n        result.append(max(node[0] for node in current))\n        for node in current:\n            if node[1] is not None: queue.append(node[1])\n            if node[2] is not None: queue.append(node[2])\n    return result\n\ndef _make_nodes(values):\n    if not values: return []\n    if values[0] is None: return [None]\n    root = [values[0], None, None]; queue = [root]; cursor = 0; position = 1\n    while cursor < len(queue) and position < len(values):\n        node = queue[cursor]; cursor += 1\n        for slot in (1, 2):\n            if position >= len(values): break\n            value = values[position]; position += 1\n            if value is not None:\n                child = [value, None, None]; node[slot] = child; queue.append(child)\n    return [root]\n")

_add(*_scenario(
    "binary-tree-right-side-view", "Read the Right Side of a Binary Tree", "A floor-map viewer lists the node visible at each depth from the hierarchy's right side.", 3, "Depth-First Search", "Medium", ["binary-tree", "dfs", "right-view", "recursion"], "right_side_view", "(level_order)",
    "Given a binary tree in level order with null placeholders, return the rightmost visible value at every depth. Use right-first DFS as described in the notes.",
    ["0 <= number of encoded positions <= 10000"], [{"input": "level_order = [1,2,3,null,5,null,4]", "output": "[1,3,4]", "explanation": "Right-first traversal reaches the visible node first at each depth."}],
    [{"name": "Right view", "input": [[1, 2, 3, None, 5, None, 4]], "expected": [1, 3, 4]}, {"name": "Left chain", "input": [[1, 2, None, 3]], "expected": [1, 2, 3]}],
    [{"name": "Empty tree", "input": [[]], "expected": []}, {"name": "Sparse right branch", "input": [[1, None, 2, 3]], "expected": [1, 2, 3]}],
    "knowledge_base/DAA/DAA UNIT-III.pdf, pp. 86-92, 'Binary Tree Right Side View'", "O(n) time and O(n) space, as stated on p. 86.", "Uses right-first depth-first traversal, one approach in the notes.", ["Visit right before left.", "The first node seen at each depth is visible from the right."]),
    "def right_side_view(level_order):\n    nodes = _make_nodes(level_order)\n    if not nodes or nodes[0] is None: return []\n    result = []\n    def visit(node, depth):\n        if node is None: return\n        if depth == len(result): result.append(node[0])\n        visit(node[2], depth+1); visit(node[1], depth+1)\n    visit(nodes[0], 0)\n    return result\n\ndef _make_nodes(values):\n    if not values: return []\n    if values[0] is None: return [None]\n    root = [values[0], None, None]; queue = [root]; cursor = 0; position = 1\n    while cursor < len(queue) and position < len(values):\n        node = queue[cursor]; cursor += 1\n        for slot in (1, 2):\n            if position >= len(values): break\n            value = values[position]; position += 1\n            if value is not None:\n                child = [value, None, None]; node[slot] = child; queue.append(child)\n    return [root]\n")

_add(*_scenario(
    "n-queens-solution-count", "Count Safe N-Queens Arrangements", "A board-generation service counts arrangements of N queens where no pair attacks along a row, column, or diagonal.", 3, "Backtracking", "Hard", ["backtracking", "n-queens", "constraints", "chessboard"], "count_n_queens", "(n)",
    "Return the number of valid arrangements for an n by n board. Place one queen per row and backtrack whenever a column or diagonal is already occupied.",
    ["1 <= n <= 12"], [{"input": "n = 4", "output": "2", "explanation": "The four-queen board has two valid arrangements."}],
    [{"name": "Four queens", "input": [4], "expected": 2}, {"name": "One queen", "input": [1], "expected": 1}],
    [{"name": "Two queens", "input": [2], "expected": 0}, {"name": "Three queens", "input": [3], "expected": 0}],
    "knowledge_base/DAA/DAA UNIT-III.pdf, pp. 99-105, 'N Queens Problem'", "The notes describe backtracking but do not state an asymptotic complexity bound.", "The exercise returns the count of arrangements rather than one board; the notes show the 4-queen solutions.", ["Place one queen in the current row.", "Reject a column or diagonal conflict and backtrack after each recursive branch."]),
    "def count_n_queens(n):\n    columns = set(); descending = set(); ascending = set(); count = 0\n    def place(row):\n        nonlocal count\n        if row == n:\n            count += 1; return\n        for column in range(n):\n            if column in columns or row-column in descending or row+column in ascending: continue\n            columns.add(column); descending.add(row-column); ascending.add(row+column)\n            place(row+1)\n            columns.remove(column); descending.remove(row-column); ascending.remove(row+column)\n    place(0)\n    return count\n")

_add(*_scenario(
    "hamiltonian-cycle-exists", "Check for a Hamiltonian Cycle", "A route planner checks whether an undirected graph has a cycle that visits every vertex exactly once and returns to its start.", 3, "Backtracking", "Hard", ["backtracking", "hamiltonian-cycle", "graph", "adjacency-matrix"], "has_hamiltonian_cycle", "(matrix)",
    "Given an undirected adjacency matrix, return True if a Hamiltonian cycle exists. Fix vertex 0 as the cycle start and use backtracking to extend a path through unused adjacent vertices.",
    ["1 <= vertex_count <= 12", "matrix is square and symmetric", "matrix entries are 0 or 1"], [{"input": "matrix = [[0,1,1,1],[1,0,1,0],[1,1,0,1],[1,0,1,0]]", "output": "True", "explanation": "A cycle 0-1-2-3-0 visits each vertex once."}],
    [{"name": "Cycle exists", "input": [[[0, 1, 1, 1], [1, 0, 1, 0], [1, 1, 0, 1], [1, 0, 1, 0]]], "expected": True}],
    [{"name": "Path without closing edge", "input": [[[0, 1, 0], [1, 0, 1], [0, 1, 0]]], "expected": False}, {"name": "Two vertices", "input": [[[0, 1], [1, 0]]], "expected": False}],
    "knowledge_base/DAA/DAA UNIT-III.pdf, pp. 106-114, 'Hamiltonian Cycle'", "The notes present a backtracking algorithm; no asymptotic complexity bound is stated.", "The graph is undirected, and vertex 0 is fixed as the starting vertex to avoid equivalent rotations.", ["Extend the path only to an adjacent unused vertex.", "After n vertices, check whether the last vertex connects to vertex 0."]),
    "def has_hamiltonian_cycle(matrix):\n    n = len(matrix)\n    if n < 3: return False\n    path = [0]\n    used = {0}\n    def extend():\n        if len(path) == n:\n            return bool(matrix[path[-1]][0])\n        for vertex in range(1, n):\n            if vertex not in used and matrix[path[-1]][vertex]:\n                used.add(vertex); path.append(vertex)\n                if extend(): return True\n                path.pop(); used.remove(vertex)\n        return False\n    return extend()\n")

_add(*_scenario(
    "gray-code-sequence", "Generate an n-Bit Gray Code", "A position encoder emits binary values in an order where adjacent values differ by one bit.", 3, "Backtracking", "Medium", ["gray-code", "recursion", "bitwise", "sequence"], "gray_code", "(n)",
    "Return the reflected n-bit Gray code sequence beginning with 0. Consecutive values, including the last and first, differ in one bit.",
    ["0 <= n <= 12"], [{"input": "n = 2", "output": "[0,1,3,2]", "explanation": "The reflected sequence changes one bit between neighbors."}],
    [{"name": "Two bits", "input": [2], "expected": [0, 1, 3, 2]}, {"name": "One bit", "input": [1], "expected": [0, 1]}],
    [{"name": "Zero bits", "input": [0], "expected": [0]}, {"name": "Three bits", "input": [3], "expected": [0, 1, 3, 2, 6, 7, 5, 4]}],
    "knowledge_base/DAA/DAA UNIT-III.pdf, pp. 119-121, 'Gray Code'", "The notes provide the backtracking/recursive construction but no asymptotic bound.", "A deterministic reflected sequence is selected because the problem accepts any valid Gray code and tests compare exact outputs.", ["Build the (n-1)-bit sequence.", "Append its reverse with the new high bit set."]),
    "def gray_code(n):\n    if n == 0: return [0]\n    previous = gray_code(n - 1)\n    return previous + [value | (1 << (n - 1)) for value in reversed(previous)]\n")

_add(*_scenario(
    "maximum-gold-backtracking", "Collect the Maximum Gold on a Grid", "A survey robot starts at any gold cell and moves up, down, left, or right without revisiting a cell; find its maximum possible collection.", 3, "Backtracking", "Hard", ["backtracking", "grid", "path-search", "maximum-gold"], "maximum_gold", "(grid)",
    "Return the largest sum along a path of non-zero cells, starting at any non-zero cell. A cell may be visited at most once; zero cells are blocked.",
    ["1 <= rows, columns <= 6 (assessment resource bound)", "0 <= grid[r][c] <= 100", "At least one cell is non-zero"], [{"input": "grid = [[0,6,0],[5,8,7],[0,9,0]]", "output": "24", "explanation": "The path 9 -> 8 -> 7 collects 24."}],
    [{"name": "Central gold path", "input": [[[0, 6, 0], [5, 8, 7], [0, 9, 0]]], "expected": 24}, {"name": "Separate gold cells", "input": [[[1, 0, 7]]], "expected": 7}],
    [{"name": "Single positive cell", "input": [[[0, 4], [0, 0]]], "expected": 4}],
    "knowledge_base/DAA/DAA UNIT-III.pdf, pp. 122-125, 'Path with Maximum Gold'", "O(n*m) time and O(n*m) space are stated in the notes; the backtracking search visits paths on the grid.", "The path may begin at any positive cell, moves four-directionally, and cannot revisit cells.", ["Try a DFS from every non-zero cell.", "Mark the current cell during recursion, then restore it while backtracking."]),
    "def maximum_gold(grid):\n    rows, columns = len(grid), len(grid[0]) if grid else 0\n    def search(row, column):\n        if not (0 <= row < rows and 0 <= column < columns) or grid[row][column] == 0: return 0\n        gold = grid[row][column]; grid[row][column] = 0\n        best = max(search(row-1,column), search(row+1,column), search(row,column-1), search(row,column+1))\n        grid[row][column] = gold\n        return gold + best\n    return max((search(r,c) for r in range(rows) for c in range(columns)), default=0)\n")

_add(*_scenario(
    "campus-bikes-minimum-assignment", "Assign Bikes at Minimum Manhattan Distance", "A campus dispatch desk assigns one distinct bike to each worker while minimizing total walking distance.", 3, "Backtracking", "Hard", ["backtracking", "assignment", "campus-bikes", "manhattan-distance"], "minimum_bike_assignment_distance", "(workers, bikes)",
    "Each worker and bike is a [row,column] location. Assign one distinct bike to every worker and return the minimum sum of Manhattan distances.",
    ["1 <= worker count <= bike count <= 10", "All coordinates are integers in [0,999]", "Locations are distinct"], [{"input": "workers = [[0,0],[2,1]], bikes = [[1,2],[3,3]]", "output": "6", "explanation": "The minimum one-to-one assignment has total Manhattan distance 6."}],
    [{"name": "Two workers", "input": [[[0, 0], [2, 1]], [[1, 2], [3, 3]]], "expected": 6}, {"name": "Three workers", "input": [[[0, 0], [1, 1], [2, 0]], [[1, 0], [2, 2], [2, 1]]], "expected": 4}],
    [{"name": "One worker", "input": [[[4, 4]], [[1, 1]]], "expected": 6}],
    "knowledge_base/DAA/DAA UNIT-III.pdf, pp. 131-133, 'Campus Bikes II'", "The notes give the small-size constraints and backtracking/memoized assignment approach; no asymptotic complexity bound is stated.", "Each bike is assigned once; Manhattan distance is used, and workers <= bikes as specified in the notes.", ["At each worker, try every unused bike.", "Memoize the minimum remaining cost by worker index and used-bike bitmask."]),
    "def minimum_bike_assignment_distance(workers, bikes):\n    memo = {}\n    def solve(worker, mask):\n        if worker == len(workers): return 0\n        key = (worker, mask)\n        if key in memo: return memo[key]\n        best = float('inf')\n        for bike, location in enumerate(bikes):\n            if not mask & (1 << bike):\n                distance = abs(workers[worker][0]-location[0]) + abs(workers[worker][1]-location[1])\n                best = min(best, distance + solve(worker+1, mask | (1 << bike)))\n        memo[key] = best\n        return best\n    return solve(0, 0)\n")


EXISTING_METADATA = {
    "majority-element-divide-and-conquer": {
        "unit_number": 1, "source_topic": "Divide and Conquer",
        "keywords": ["majority element", "divide and conquer", "recursion", "array"],
        "source_reference": "knowledge_base/DAA/DAA UNIT-I.pdf, pp. 58-60, 'Majority Element'",
        "expected_complexity": "O(n log n) time; O(log n) recursion-stack space",
        "assumptions": "Input is a non-empty integer array, as in the notes' problem definition.",
    },
    "fixed-point-binary-search": {
        "unit_number": 2, "source_topic": "Binary Search",
        "keywords": ["fixed point", "sorted distinct array", "binary search"],
        "source_reference": "knowledge_base/DAA/UNIT-II_DAA.pdf, pp. 16-18, 'Find the fixed point in a given array'",
        "expected_complexity": "O(log n) time; O(1) auxiliary space",
        "assumptions": "Empty input returns -1 as an exercise extension.",
    },
    "koko-minimum-eating-speed": {
        "unit_number": 2, "source_topic": "Binary Search",
        "keywords": ["binary search on answer", "minimum feasible speed", "piles"],
        "source_reference": "knowledge_base/DAA/UNIT-II_DAA.pdf, pp. 26-28, 'Koko Eating Bananas'",
        "expected_complexity": "O(N log M) time; O(1) auxiliary space",
        "assumptions": "hours >= pile count so a feasible positive speed exists.",
    },
    "fractional-knapsack-greedy": {
        "unit_number": 2, "source_topic": "Greedy Method",
        "keywords": ["fractional knapsack", "profit weight ratio", "greedy"],
        "source_reference": "knowledge_base/DAA/UNIT-II_DAA.pdf, pp. 39-43, 'Greedy Knapsack Problem (Fractional Knapsack)'",
        "expected_complexity": "O(n log n) time including sorting; auxiliary space is not stated in the notes",
        "assumptions": "Items use object fields weight and profit; numeric results use a 1e-6 comparison tolerance.",
    },
    "kruskal-minimum-spanning-tree": {
        "unit_number": 2, "source_topic": "Minimum Spanning Tree",
        "keywords": ["Kruskal", "minimum spanning tree", "union find", "cycle detection"],
        "source_reference": "knowledge_base/DAA/UNIT-II_DAA.pdf, pp. 47-53, 'Kruskal's Algorithm'",
        "expected_complexity": "O(E log E) overall; Find/Union approximately O(E log V) per the notes",
        "assumptions": "Vertices are zero-based and disconnected input returns -1.",
    },
    "dijkstra-single-source-shortest-path": {
        "unit_number": 2, "source_topic": "Single-Source Shortest Paths",
        "keywords": ["Dijkstra", "non-negative weights", "shortest path", "weighted graph"],
        "source_reference": "knowledge_base/DAA/UNIT-II_DAA.pdf, pp. 59-62, 'Single source shortest path Problem'",
        "expected_complexity": "O(V^2) with the array implementation; O((V + E) log V) with a min-heap",
        "assumptions": "Edges are undirected, vertices are zero-based, and unreachable distances are returned as -1.",
    },
}

COMPLEXITY_DETAILS = {
    "recursive-fibonacci-sequence": "Notes give the recursive recurrence but no bound; direct recursion is O(2^n) time and O(n) stack (implementation analysis).",
    "recursive-climbing-stairs": "Notes give the recurrence but no bound; direct recursion is O(2^n) time and O(n) stack (implementation analysis).",
    "recursive-reverse-string": "O(n^2) time is explicitly analyzed in the notes; recursion stack is O(n).",
    "recursive-happy-number": "O(log n) per digit-square transformation and O(log n) recursive stack are stated in the notes.",
    "recursive-euclidean-gcd": "O(log(min(a,b))) time and O(log(min(a,b))) recursive stack are stated in the notes.",
    "strobogrammatic-numbers-by-length": "The notes state O(5^(n/2)) generation time; output storage is O(n*5^(n/2)) (output-size analysis).",
    "quick-sort-in-place": "Notes analyze average O(n log n) and worst O(n^2) time; recursion stack is O(log n) average and O(n) worst for this partition implementation.",
    "merge-sort-arrays": "O(n log n) time follows from the recurrence; O(n) auxiliary merge storage is used by this implementation.",
    "divide-conquer-power": "O(log |n|) time and O(log |n|) recursive stack are stated in the notes.",
    "median-two-sorted-arrays": "O(log(m+n)) runtime is stated in the notes; the iterative partition uses O(1) auxiliary space.",
    "smallest-common-element-rows": "Notes specify scanning the first row and binary-searching remaining rows; derived bound O(C*R*log C) time and O(1) auxiliary space.",
    "longest-common-prefix-divide-conquer": "O(N*M) time and O(log N) recursion stack are stated in the notes.",
    "minimum-product-subset": "O(n) time and O(1) auxiliary space are stated in the notes.",
    "stock-best-single-transaction": "O(N) time and O(1) auxiliary space are stated in the notes.",
    "stock-best-unlimited-transactions": "Type II notes do not give a bound; adjacent-difference scan is O(n) time and O(1) extra space (implementation analysis).",
    "prim-minimum-spanning-tree": "Notes give O(V^2) for matrix/simple search and O(E log V) for heap/list; corresponding storage is O(V^2) or O(V+E).",
    "breadth-first-graph-traversal": "O(V+E) time and O(V) queue/visited space are stated in the notes.",
    "depth-first-graph-traversal": "O(V+E) time and O(V) maximum stack space are stated in the notes.",
    "maximum-area-island": "O(m*n) time and O(m*n) space are stated in the notes.",
    "count-distinct-island-shapes": "O(n*m) time and O(n*m) space are stated in the notes.",
    "lonely-binary-tree-nodes": "Notes show BFS without a bound; this implementation is O(n) time and O(n) queue space.",
    "symmetric-binary-tree": "O(N) time and O(N) worst-case space are stated in the notes.",
    "balanced-binary-tree": "Optimized method is O(N) time and O(H) recursive stack, as stated in the notes.",
    "binary-tree-level-averages": "O(n) time and O(n) queue space are stated in the notes.",
    "largest-value-each-tree-row": "O(n) time and O(n) space are stated in the notes.",
    "binary-tree-right-side-view": "O(n) time and O(n) space are stated in the notes.",
    "n-queens-solution-count": "Notes describe backtracking but give no bound; search is O(n!) worst-case with O(n) placement state (implementation analysis).",
    "hamiltonian-cycle-exists": "Notes describe backtracking but give no bound; worst-case search is O(V!) time and O(V) path state (implementation analysis).",
    "gray-code-sequence": "Notes give recursive construction but no bound; generation is O(2^n) time and O(2^n) output space (implementation analysis).",
    "maximum-gold-backtracking": "Notes report O(n*m) time/space, but that time bound does not account for enumerating simple paths; exhaustive backtracking is exponential in the cell count in the worst case, with O(n*m) state.",
    "campus-bikes-minimum-assignment": "Notes give memoized backtracking and worker/bike limits but no bound; bitmask DP is O(W*B*2^B) time and O(W*2^B) memo space (implementation analysis).",
    "majority-element-divide-and-conquer": "O(n log n) time and O(log n) recursion-stack space are stated in the notes.",
    "fixed-point-binary-search": "O(log n) time and O(1) auxiliary space are stated in the notes.",
    "koko-minimum-eating-speed": "O(N log M) time and O(1) auxiliary space are stated in the notes.",
    "fractional-knapsack-greedy": "O(n log n) time including sorting is stated in the notes; sorting-copy space is O(n) for this implementation.",
    "kruskal-minimum-spanning-tree": "O(E log E) overall is stated in the notes; edge storage and disjoint-set storage are O(E+V) for this implementation.",
    "dijkstra-single-source-shortest-path": "Notes state O(V^2) for the array implementation and O((V+E) log V) for a heap; this adjacency-matrix reference uses O(V^2) space.",
}

for slug, complexity in COMPLEXITY_DETAILS.items():
    if slug in METADATA:
        METADATA[slug]["expected_complexity"] = complexity
    if slug in EXISTING_METADATA:
        EXISTING_METADATA[slug]["expected_complexity"] = complexity

EXISTING_REFERENCE_SOLUTIONS = {
    "majority-element-divide-and-conquer": {
        "python": "def majority_element(nums):\n    def solve(left, right):\n        if left == right: return nums[left]\n        middle = (left + right) // 2\n        first, second = solve(left, middle), solve(middle + 1, right)\n        if first == second: return first\n        length = right - left + 1\n        first_count = sum(nums[i] == first for i in range(left, right + 1))\n        second_count = sum(nums[i] == second for i in range(left, right + 1))\n        if first_count > length // 2: return first\n        if second_count > length // 2: return second\n        return -1\n    return solve(0, len(nums) - 1)\n",
        "javascript": "function majority_element(nums) { function solve(left,right) { if(left===right) return nums[left]; const middle=Math.floor((left+right)/2); const a=solve(left,middle), b=solve(middle+1,right); if(a===b)return a; let ca=0,cb=0; for(let i=left;i<=right;i++){if(nums[i]===a)ca++;if(nums[i]===b)cb++;} const half=Math.floor((right-left+1)/2); return ca>half?a:(cb>half?b:-1); } return solve(0,nums.length-1); }\n",
    },
    "fixed-point-binary-search": {
        "python": "def find_fixed_point(values):\n    low, high = 0, len(values)-1\n    while low <= high:\n        middle = (low+high)//2\n        if values[middle] == middle: return middle\n        if values[middle] < middle: low = middle+1\n        else: high = middle-1\n    return -1\n",
        "javascript": "function find_fixed_point(values) { let low=0, high=values.length-1; while(low<=high){const mid=Math.floor((low+high)/2); if(values[mid]===mid)return mid; if(values[mid]<mid)low=mid+1; else high=mid-1;} return -1; }\n",
    },
    "koko-minimum-eating-speed": {
        "python": "def min_processing_speed(piles, hours):\n    low, high = 1, max(piles)\n    while low < high:\n        speed = (low+high)//2\n        needed = sum((pile+speed-1)//speed for pile in piles)\n        if needed <= hours: high = speed\n        else: low = speed+1\n    return low\n",
        "javascript": "function min_processing_speed(piles,hours) { let low=1, high=Math.max(...piles); while(low<high){const speed=Math.floor((low+high)/2); const needed=piles.reduce((sum,pile)=>sum+Math.ceil(pile/speed),0); if(needed<=hours)high=speed; else low=speed+1;} return low; }\n",
    },
    "fractional-knapsack-greedy": {
        "python": "def fractional_knapsack(items, capacity):\n    total=0.0\n    for item in sorted(items,key=lambda x:x['profit']/x['weight'],reverse=True):\n        weight=min(capacity,item['weight']); total += item['profit']*weight/item['weight']; capacity -= weight\n        if capacity <= 0: break\n    return total\n",
        "javascript": "function fractional_knapsack(items,capacity) { let total=0; for(const item of items.slice().sort((a,b)=>b.profit/b.weight-a.profit/a.weight)){const weight=Math.min(capacity,item.weight); total+=item.profit*weight/item.weight; capacity-=weight; if(capacity<=0)break;} return total; }\n",
    },
    "kruskal-minimum-spanning-tree": {
        "python": "def minimum_spanning_tree_cost(vertex_count, edges):\n    parent=list(range(vertex_count))\n    def find(x):\n        if parent[x]!=x: parent[x]=find(parent[x])\n        return parent[x]\n    total=used=0\n    for a,b,cost in sorted(edges,key=lambda edge:edge[2]):\n        ra,rb=find(a),find(b)\n        if ra!=rb: parent[ra]=rb; total+=cost; used+=1\n        if used==vertex_count-1:return total\n    return 0 if vertex_count==1 else -1\n",
        "javascript": "function minimum_spanning_tree_cost(n,edges) { const parent=Array.from({length:n},(_,i)=>i); function find(x){if(parent[x]!==x)parent[x]=find(parent[x]);return parent[x];} let total=0,used=0; for(const [a,b,cost] of edges.slice().sort((x,y)=>x[2]-y[2])){const ra=find(a),rb=find(b);if(ra!==rb){parent[ra]=rb;total+=cost;used++;if(used===n-1)return total;}} return n===1?0:-1; }\n",
    },
    "dijkstra-single-source-shortest-path": {
        "python": "def dijkstra_distances(vertex_count, edges, source):\n    inf=float('inf'); costs=[[inf]*vertex_count for _ in range(vertex_count)]\n    for a,b,w in edges: costs[a][b]=min(costs[a][b],w); costs[b][a]=min(costs[b][a],w)\n    dist=costs[source][:]; dist[source]=0; seen=[False]*vertex_count\n    for _ in range(vertex_count):\n        current=min((i for i in range(vertex_count) if not seen[i]),key=lambda i:dist[i],default=-1)\n        if current<0 or dist[current]==inf: break\n        seen[current]=True\n        for neighbor in range(vertex_count):\n            candidate=dist[current]+costs[current][neighbor]\n            if not seen[neighbor] and candidate<dist[neighbor]: dist[neighbor]=candidate\n    return [-1 if value==inf else value for value in dist]\n",
        "javascript": "function dijkstra_distances(n,edges,source) { const inf=Number.POSITIVE_INFINITY; const cost=Array.from({length:n},()=>Array(n).fill(inf)); for(const [a,b,w] of edges){cost[a][b]=Math.min(cost[a][b],w);cost[b][a]=Math.min(cost[b][a],w);} const dist=cost[source].slice(); dist[source]=0; const seen=Array(n).fill(false); for(let step=0;step<n;step++){let current=-1;for(let i=0;i<n;i++)if(!seen[i]&&(current<0||dist[i]<dist[current]))current=i;if(current<0||dist[current]===inf)break;seen[current]=true;for(let j=0;j<n;j++){const candidate=dist[current]+cost[current][j];if(!seen[j]&&candidate<dist[j])dist[j]=candidate;}}return dist.map(value=>value===inf?-1:value); }\n",
    },
}

for scenario in SCENARIOS:
    scenario["expected_complexity"] = COMPLEXITY_DETAILS[scenario["slug"]]
    scenario["task_description"] += f"\n\nComplexity interpretation: {COMPLEXITY_DETAILS[scenario['slug']]}"
    scenario["reference_solutions"] = REFERENCE_SOLUTIONS[scenario["slug"]]