"""DAA coding scenarios grounded in the study material under knowledge_base/DAA."""

SCENARIO_CODING_QUESTIONS = [
    {
        "slug": "majority-element-divide-and-conquer",
        "title": "Find the Majority Element in an Event Stream",
        "scenario_title": "Detecting a Dominant Product in a Live Catalog",
        "difficulty": "Medium",
        "category": "Divide and Conquer",
        "tags": ["majority-element", "divide-and-conquer", "recursion", "arrays"],
        "scenario_description": (
            "A commerce dashboard samples product IDs from a live event batch and needs to identify "
            "whether one product accounts for more than half of all observations. Use the divide-and-conquer "
            "approach from the DAA notes; return -1 when no majority exists."
        ),
        "task_description": (
            "Implement majority_element(nums). Return the value that appears strictly more than floor(n / 2) "
            "times, or -1 if no such value exists. Use divide and conquer: find candidates in each half, "
            "then count those candidates in the current range before returning one.\n\n"
            "Input: nums, a non-empty list of integers.\n"
            "Output: the majority integer, or -1.\n"
            "Exercise bound: 1 <= len(nums) <= 100000; this upper bound is an implementation assumption, "
            "not stated in the cited notes.\n"
            "Expected approach: divide and conquer. Expected complexity from the notes: O(n log n) time "
            "and O(log n) recursion-stack space."
        ),
        "constraints": [
            "Exercise assumption: 1 <= len(nums) <= 100000",
            "Each element is an integer",
            "A majority element must occur more than floor(n / 2) times",
        ],
        "examples": [
            {"input": "nums = [3, 2, 3]", "output": "3", "explanation": "3 appears twice, more than half of the three values."},
            {"input": "nums = [1, 2, 2, 1, 3, 1]", "output": "-1", "explanation": "No value appears more than three times."},
        ],
        "starter_code": {
            "python": "def majority_element(nums):\n    # TODO: Use divide and conquer.\n    pass\n",
            "javascript": "function majority_element(nums) {\n  // TODO: Use divide and conquer.\n}\n",
        },
        "entry_point": "majority_element",
        "test_cases": [
            {"name": "Majority in odd-sized array", "input": [[3, 2, 3]], "expected": 3},
            {"name": "Majority crossing the midpoint", "input": [[2, 2, 1, 1, 1, 2, 2]], "expected": 2},
            {"name": "No majority", "input": [[1, 2, 2, 1, 3, 1]], "expected": -1},
        ],
        "hidden_test_cases": [
            {"name": "Single element", "input": [[9]], "expected": 9},
            {"name": "Even array without majority", "input": [[1, 2, 3, 4]], "expected": -1},
            {"name": "Negative majority", "input": [[-2, -2, -2, 3, 4]], "expected": -2},
        ],
        "hints": [
            "Recursively get one majority candidate from each half.",
            "If the candidates differ, count each over the current range and require a strict majority.",
        ],
    },
    {
        "slug": "fixed-point-binary-search",
        "title": "Find a Fixed Point in a Sorted Array",
        "scenario_title": "Index Calibration for a Sorted Inventory Feed",
        "difficulty": "Easy",
        "category": "Binary Search",
        "tags": ["binary-search", "sorted-array", "fixed-point"],
        "scenario_description": (
            "An inventory feed contains distinct integer calibration values in ascending order. Find a "
            "position whose value equals its zero-based index, without scanning the entire feed."
        ),
        "task_description": (
            "Implement find_fixed_point(values). The input is sorted in ascending order and contains distinct "
            "integers, which may be negative. Return an index i where values[i] == i, or -1 if none exists.\n\n"
            "Input: values, a sorted list of distinct integers.\n"
            "Output: the matching index, or -1.\n"
            "Expected approach from the notes: iterative binary search. Expected complexity: O(log n) time "
            "and O(1) auxiliary space. For an empty list, return -1 (implementation assumption)."
        ),
        "constraints": [
            "0 <= len(values) <= 100000",
            "values is sorted in strictly increasing order",
            "Values may be negative",
        ],
        "examples": [
            {"input": "values = [-10, -5, 0, 3, 7]", "output": "3", "explanation": "values[3] equals 3."},
            {"input": "values = [-10, -5, 3, 4, 7, 9]", "output": "-1", "explanation": "No index equals its value."},
        ],
        "starter_code": {
            "python": "def find_fixed_point(values):\n    # TODO: Use iterative binary search.\n    pass\n",
            "javascript": "function find_fixed_point(values) {\n  // TODO: Use iterative binary search.\n}\n",
        },
        "entry_point": "find_fixed_point",
        "test_cases": [
            {"name": "Fixed point in the middle", "input": [[-10, -5, 0, 3, 7]], "expected": 3},
            {"name": "Fixed point at index zero", "input": [[0, 2, 5, 8, 17]], "expected": 0},
            {"name": "No fixed point", "input": [[-10, -5, 3, 4, 7, 9]], "expected": -1},
        ],
        "hidden_test_cases": [
            {"name": "Empty input assumption", "input": [[]], "expected": -1},
            {"name": "Fixed point at final index", "input": [[-3, -1, 1, 3]], "expected": 3},
        ],
        "hints": [
            "Compare values[mid] with mid; the sorted-distinct condition tells you which half can contain a fixed point.",
            "Use an iterative search to keep auxiliary space constant.",
        ],
    },
    {
        "slug": "koko-minimum-eating-speed",
        "title": "Find the Minimum Feasible Processing Speed",
        "scenario_title": "Shift Planning for a Batch Packaging Line",
        "difficulty": "Medium",
        "category": "Binary Search",
        "tags": ["binary-search", "answer-space", "greedy-check"],
        "scenario_description": (
            "A packaging line processes one batch per hour at a chosen constant rate. Find the slowest rate "
            "that finishes every batch before the shift ends, using the notes' binary search over possible rates."
        ),
        "task_description": (
            "Implement min_processing_speed(piles, hours). In each hour, one pile is selected and up to the "
            "chosen speed is processed; a partially filled final hour still counts as one hour. Return the "
            "minimum positive integer speed that finishes all piles within hours.\n\n"
            "Input: piles, a non-empty list of positive integers; hours, an integer >= len(piles).\n"
            "Output: the minimum feasible speed.\n"
            "Exercise assumption: hours >= len(piles), so a positive feasible speed exists.\n"
            "Expected complexity from the notes: O(N log M) time, where N is the number of piles and M is "
            "the largest pile; O(1) auxiliary space."
        ),
        "constraints": [
            "1 <= len(piles) <= 100000",
            "1 <= piles[i] <= 1000000000",
            "Exercise assumption: len(piles) <= hours <= 1000000000",
        ],
        "examples": [
            {"input": "piles = [3, 6, 7, 11], hours = 8", "output": "4", "explanation": "Speed 4 takes 1 + 2 + 2 + 3 = 8 hours."},
            {"input": "piles = [30, 11, 23, 4, 20], hours = 6", "output": "23", "explanation": "23 is the minimum speed that meets the six-hour limit."},
        ],
        "starter_code": {
            "python": "def min_processing_speed(piles, hours):\n    # TODO: Binary search the possible speed.\n    pass\n",
            "javascript": "function min_processing_speed(piles, hours) {\n  // TODO: Binary search the possible speed.\n}\n",
        },
        "entry_point": "min_processing_speed",
        "test_cases": [
            {"name": "Standard shift", "input": [[3, 6, 7, 11], 8], "expected": 4},
            {"name": "One hour per pile", "input": [[30, 11, 23, 4, 20], 5], "expected": 30},
            {"name": "Tightened shift limit", "input": [[30, 11, 23, 4, 20], 6], "expected": 23},
        ],
        "hidden_test_cases": [
            {"name": "Minimum feasible speed", "input": [[5, 4], 9], "expected": 1},
            {"name": "Single large pile", "input": [[1000000000], 1], "expected": 1000000000},
        ],
        "hints": [
            "Search the answer range from 1 to the largest pile.",
            "For a proposed speed k, sum ceil(pile / k) and keep the lower half when the hours fit.",
        ],
    },
    {
        "slug": "fractional-knapsack-greedy",
        "title": "Maximize Value with Fractional Knapsack",
        "scenario_title": "Loading Divisible Emergency Supplies",
        "difficulty": "Medium",
        "category": "Greedy Method",
        "tags": ["greedy", "fractional-knapsack", "sorting", "optimization"],
        "scenario_description": (
            "An emergency aircraft has limited cargo capacity and can split divisible supply lots. Choose "
            "whole lots or fractions to maximize total value, following the notes' profit-to-weight greedy rule."
        ),
        "task_description": (
            "Implement fractional_knapsack(items, capacity). Each item has positive weight and profit and may "
            "be selected fractionally. Return the maximum total profit as a number. Sort by decreasing "
            "profit/weight ratio, take each item fully while possible, then take the needed fraction of the "
            "next item.\n\n"
            "Input: items, a list of objects with integer keys weight and profit; capacity, a non-negative number.\n"
            "Output: maximum profit, compared with a 1e-6 numeric tolerance.\n"
            "Expected time from the notes: O(n log n), including sorting. The notes do not state auxiliary "
            "space complexity; O(n) is sufficient for a sorted copy (implementation assumption)."
        ),
        "constraints": [
            "0 <= len(items) <= 100000",
            "Each item has weight > 0 and profit > 0",
            "capacity >= 0",
            "Items are divisible; each selected fraction is between 0 and 1",
        ],
        "examples": [
            {"input": "items = [{weight: 10, profit: 60}, {weight: 20, profit: 100}, {weight: 30, profit: 120}], capacity = 50", "output": "240.0", "explanation": "Take the first two items and 2/3 of the third."},
        ],
        "starter_code": {
            "python": "def fractional_knapsack(items, capacity):\n    # TODO: Sort by profit-to-weight ratio and take fractions.\n    pass\n",
            "javascript": "function fractional_knapsack(items, capacity) {\n  // TODO: Sort by profit-to-weight ratio and take fractions.\n}\n",
        },
        "entry_point": "fractional_knapsack",
        "test_cases": [
            {"name": "Fraction of final item", "input": [[{"weight": 10, "profit": 60}, {"weight": 20, "profit": 100}, {"weight": 30, "profit": 120}], 50], "expected": 240.0},
            {"name": "Items require reordering by ratio", "input": [[{"weight": 12, "profit": 24}, {"weight": 7, "profit": 13}, {"weight": 11, "profit": 23}, {"weight": 8, "profit": 15}], 26], "expected": 52.625},
        ],
        "hidden_test_cases": [
            {"name": "Zero capacity", "input": [[{"weight": 2, "profit": 9}], 0], "expected": 0.0},
            {"name": "Capacity covers all items", "input": [[{"weight": 3, "profit": 4}, {"weight": 5, "profit": 12}], 10], "expected": 16.0},
        ],
        "hints": [
            "Compare items by profit / weight, not by profit alone.",
            "The final selected item may contribute only a fraction of its weight and profit.",
        ],
    },
    {
        "slug": "kruskal-minimum-spanning-tree",
        "title": "Connect Sites at Minimum Total Cost",
        "scenario_title": "Building a Low-Cost Warehouse Network",
        "difficulty": "Medium",
        "category": "Minimum Spanning Tree",
        "tags": ["kruskal", "minimum-spanning-tree", "union-find", "greedy", "graphs"],
        "scenario_description": (
            "A logistics team must connect all warehouse sites using candidate links with different costs. "
            "Select a minimum-cost spanning tree with Kruskal's algorithm, rejecting edges that form cycles."
        ),
        "task_description": (
            "Implement minimum_spanning_tree_cost(vertex_count, edges). Each undirected edge is [u, v, cost], "
            "and vertices are numbered from 0 to vertex_count - 1 (exercise input convention). Return the "
            "total cost of a minimum spanning tree. Return -1 when the graph is disconnected (output convention "
            "added for this exercise).\n\n"
            "Use Kruskal's algorithm: process edges in increasing cost, use disjoint sets to test whether an "
            "edge joins different components, and stop after vertex_count - 1 edges.\n"
            "Expected time from the notes: O(E log E) with edge sorting/priority queue and disjoint-set "
            "operations. Auxiliary space is O(V + E) for the edge collection and parent array (implementation assumption)."
        ),
        "constraints": [
            "1 <= vertex_count <= 100000",
            "0 <= len(edges) <= 200000",
            "Each edge has distinct endpoints in [0, vertex_count)",
            "Edge costs are integers; parallel edges may occur",
        ],
        "examples": [
            {"input": "vertex_count = 4, edges = [[0,1,1], [1,2,2], [2,3,3], [0,3,10]]", "output": "6", "explanation": "The three cheapest non-cycling edges connect all four sites."},
        ],
        "starter_code": {
            "python": "def minimum_spanning_tree_cost(vertex_count, edges):\n    # TODO: Use Kruskal's algorithm and disjoint sets.\n    pass\n",
            "javascript": "function minimum_spanning_tree_cost(vertex_count, edges) {\n  // TODO: Use Kruskal's algorithm and disjoint sets.\n}\n",
        },
        "entry_point": "minimum_spanning_tree_cost",
        "test_cases": [
            {"name": "Basic connected graph", "input": [4, [[0, 1, 1], [1, 2, 2], [2, 3, 3], [0, 3, 10]]], "expected": 6},
            {"name": "Cycle edge is rejected", "input": [3, [[0, 1, 1], [1, 2, 2], [0, 2, 5]]], "expected": 3},
        ],
        "hidden_test_cases": [
            {"name": "Disconnected sites", "input": [3, [[0, 1, 4]]], "expected": -1},
            {"name": "Single site", "input": [1, []], "expected": 0},
        ],
        "hints": [
            "Sort all edges by cost and initialize each vertex in its own set.",
            "Add an edge only when Find(u) and Find(v) return different representatives, then Union them.",
        ],
    },
    {
        "slug": "dijkstra-single-source-shortest-path",
        "title": "Find Shortest Travel Times from One Hub",
        "scenario_title": "Routing from a Regional Dispatch Center",
        "difficulty": "Medium",
        "category": "Single-Source Shortest Paths",
        "tags": ["dijkstra", "greedy", "weighted-graph", "shortest-path"],
        "scenario_description": (
            "A dispatch center needs the minimum travel cost from one hub to every other station over "
            "non-negative road costs. Compute all distances using Dijkstra's greedy selection and relaxation steps."
        ),
        "task_description": (
            "Implement dijkstra_distances(vertex_count, edges, source). Each edge is an undirected [u, v, "
            "weight] road with a non-negative weight. Return a list of shortest distances from source; use -1 "
            "for an unreachable vertex (output convention added for this exercise).\n\n"
            "Exercise input assumptions: roads are undirected and vertices are numbered from 0.\n"
            "Input: vertex_count, edges, source.\n"
            "Output: a list of vertex_count distances.\n"
            "Use the array-based implementation described in the notes: repeatedly select the unprocessed "
            "vertex with minimum tentative distance and relax its neighbors. Expected time from the notes: "
            "O(V^2). Space O(V^2) follows from the adjacency-matrix representation used here (implementation assumption)."
        ),
        "constraints": [
            "1 <= vertex_count <= 1000",
            "0 <= len(edges) <= 10000",
            "0 <= source < vertex_count",
            "All edge weights are non-negative integers",
        ],
        "examples": [
            {"input": "vertex_count = 5, edges = [[0,1,4], [0,2,1], [2,1,2], [1,3,1]], source = 0", "output": "[0, 3, 1, 4, -1]", "explanation": "The fifth vertex is unreachable from source 0."},
        ],
        "starter_code": {
            "python": "def dijkstra_distances(vertex_count, edges, source):\n    # TODO: Use greedy selection and relaxation.\n    pass\n",
            "javascript": "function dijkstra_distances(vertex_count, edges, source) {\n  // TODO: Use greedy selection and relaxation.\n}\n",
        },
        "entry_point": "dijkstra_distances",
        "test_cases": [
            {"name": "Routes through an intermediate station", "input": [5, [[0, 1, 4], [0, 2, 1], [2, 1, 2], [1, 3, 1]], 0], "expected": [0, 3, 1, 4, -1]},
            {"name": "Direct path is already shortest", "input": [3, [[0, 1, 2], [1, 2, 2], [0, 2, 9]], 0], "expected": [0, 2, 4]},
        ],
        "hidden_test_cases": [
            {"name": "Zero-weight edges", "input": [3, [[0, 1, 0], [1, 2, 5]], 0], "expected": [0, 0, 5]},
            {"name": "Single station", "input": [1, [], 0], "expected": [0]},
        ],
        "hints": [
            "Initialize the source distance to 0 and all other distances to infinity.",
            "After selecting the closest unprocessed vertex, relax each adjacent vertex only if the new distance is smaller.",
        ],
    },
]

DAA_SCENARIO_METADATA = {
    "majority-element-divide-and-conquer": {
        "source_reference": "knowledge_base/DAA/DAA UNIT-I.pdf, pp. 58-60, 'Majority Element'",
        "expected_complexity": "O(n log n) time; O(log n) recursion-stack space",
    },
    "fixed-point-binary-search": {
        "source_reference": "knowledge_base/DAA/UNIT-II_DAA.pdf, pp. 16-18, 'Find the fixed point in a given array'",
        "expected_complexity": "O(log n) time; O(1) auxiliary space (iterative binary search)",
    },
    "koko-minimum-eating-speed": {
        "source_reference": "knowledge_base/DAA/UNIT-II_DAA.pdf, pp. 26-28, 'Koko Eating Bananas'",
        "expected_complexity": "O(N log M) time; O(1) auxiliary space",
    },
    "fractional-knapsack-greedy": {
        "source_reference": "knowledge_base/DAA/UNIT-II_DAA.pdf, pp. 39-43, 'Greedy Knapsack Problem (Fractional Knapsack)'",
        "expected_complexity": "O(n log n) time including sorting; auxiliary space is not stated in the notes",
    },
    "kruskal-minimum-spanning-tree": {
        "source_reference": "knowledge_base/DAA/UNIT-II_DAA.pdf, pp. 47-53, 'Kruskal's Algorithm'",
        "expected_complexity": "O(E log E) overall; Find/Union is approximately O(E log V) per the notes",
    },
    "dijkstra-single-source-shortest-path": {
        "source_reference": "knowledge_base/DAA/UNIT-II_DAA.pdf, pp. 59-62, 'Single source shortest path Problem'",
        "expected_complexity": "O(V^2) with the array-based implementation; O((V + E) log V) with a min-heap",
    },
}