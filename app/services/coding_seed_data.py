"""
Seed data providing rich, realistic scenario-based coding challenges.
Each challenge provides production background context, detailed constraints,
starter code for Python and JavaScript, and verified sample + hidden test cases.
"""

from threading import Lock

from app.services.daa_coding_scenarios import SCENARIO_CODING_QUESTIONS as DAA_SCENARIO_CODING_QUESTIONS
from app.services.daa_scenario_expansion import (
    EXISTING_METADATA,
    EXISTING_REFERENCE_SOLUTIONS,
    METADATA as EXPANDED_METADATA,
    REFERENCE_SOLUTIONS as EXPANDED_REFERENCE_SOLUTIONS,
    SCENARIOS as EXPANDED_SCENARIOS,
)

for _scenario in DAA_SCENARIO_CODING_QUESTIONS:
    _scenario["scenario_id"] = _scenario["slug"]
    _scenario.update(EXISTING_METADATA[_scenario["slug"]])
    _scenario["source_pdf_filename"] = _scenario["source_reference"].split(",", 1)[0].rsplit("/", 1)[-1]
    _scenario["source_page_reference"] = _scenario["source_reference"].split(",", 1)[1].strip()
    _scenario["reference_solutions"] = EXISTING_REFERENCE_SOLUTIONS[_scenario["slug"]]

DAA_SCENARIO_CODING_QUESTIONS.extend(EXPANDED_SCENARIOS)
SCENARIO_CODING_QUESTIONS = DAA_SCENARIO_CODING_QUESTIONS
DAA_SCENARIO_METADATA = {**EXISTING_METADATA, **EXPANDED_METADATA}
DAA_REFERENCE_SOLUTIONS = {**EXISTING_REFERENCE_SOLUTIONS, **EXPANDED_REFERENCE_SOLUTIONS}
_coding_question_seed_lock = Lock()
for _metadata in DAA_SCENARIO_METADATA.values():
    _source_parts = _metadata["source_reference"].split(",", 1)
    _metadata["source_pdf_filename"] = _source_parts[0].rsplit("/", 1)[-1]
    _metadata["source_page_reference"] = _source_parts[1].strip()

LEGACY_SCENARIO_CODING_QUESTIONS = [
    {
        "slug": "rate-limiter-sliding-window",
        "title": "API Gateway Rate Limiter with Sliding Window",
        "scenario_title": "High-Traffic Payment Gateway Throttling System",
        "difficulty": "Medium",
        "category": "System Design & Concurrency",
        "tags": ["sliding-window", "rate-limiting", "api-gateway", "queues"],
        "scenario_description": (
            "You are a Staff Infrastructure Engineer at a global payment processor. "
            "During flash shopping festivals, automated third-party merchant bots flood your payment "
            "charge endpoints with bursts of concurrent requests, threatening downstream SQL database availability. "
            "Your team needs an in-memory sliding window rate limiter deployed inside the API gateway. "
            "The limiter must track individual client request timestamps and reject requests exceeding "
            "the permitted quota within any dynamic window."
        ),
        "task_description": (
            "Implement the function simulate_rate_limiter(requests, max_requests, window_seconds).\n\n"
            "Arguments:\n"
            "- requests: list of dicts [{'client_id': str, 'timestamp': int}], ordered chronologically by timestamp.\n"
            "- max_requests: int (maximum requests permitted within the rolling window, e.g. 3).\n"
            "- window_seconds: int (duration of the sliding window in seconds, e.g. 10).\n\n"
            "Rules:\n"
            "- A request at time T is ALLOWED if the count of strictly prior accepted requests for that client "
            "in the time range (T - window_seconds, T] is strictly less than max_requests.\n"
            "- If allowed, record the timestamp for that client and return True for this request.\n"
            "- If the limit is reached, reject the request (do NOT record the timestamp) and return False.\n"
            "- Return a list of booleans corresponding to each request in input order."
        ),
        "constraints": [
            "1 <= len(requests) <= 1000",
            "1 <= max_requests <= 50",
            "1 <= window_seconds <= 3600",
            "Timestamps are non-decreasing integers (1 <= timestamp <= 10^9)",
            "client_id is non-empty alphanumeric string"
        ],
        "examples": [
            {
                "input": "requests = [{'client_id': 'A', 'timestamp': 1}, {'client_id': 'A', 'timestamp': 2}, {'client_id': 'A', 'timestamp': 3}, {'client_id': 'A', 'timestamp': 4}], max_requests = 3, window_seconds = 10",
                "output": "[True, True, True, False]",
                "explanation": "Client A makes 4 requests in 4 seconds. Quota is 3 within 10s. The 4th request is rejected."
            },
            {
                "input": "requests = [{'client_id': 'A', 'timestamp': 1}, {'client_id': 'B', 'timestamp': 2}, {'client_id': 'A', 'timestamp': 12}], max_requests = 1, window_seconds = 10",
                "output": "[True, True, True]",
                "explanation": "Client B has independent quota. At timestamp 12, client A's timestamp 1 is outside the window (12 - 10 = 2), so request 12 is allowed."
            }
        ],
        "starter_code": {
            "python": '''def simulate_rate_limiter(requests: list, max_requests: int, window_seconds: int) -> list:
    """
    Simulate a sliding window rate limiter.
    
    :param requests: list of dicts [{'client_id': str, 'timestamp': int}]
    :param max_requests: maximum allowed requests per rolling window
    :param window_seconds: duration of the rolling window in seconds
    :return: list of bool indicating whether each request was allowed (True) or rejected (False)
    """
    # TODO: Implement sliding window rate limiter
    results = []
    
    return results
''',
            "javascript": '''function simulate_rate_limiter(requests, maxRequests, windowSeconds) {
  // TODO: Implement sliding window rate limiter
  const results = [];

  return results;
}
'''
        },
        "entry_point": "simulate_rate_limiter",
        "test_cases": [
            {
                "name": "Standard single-client quota burst",
                "input": [
                    [
                        {"client_id": "merchant_1", "timestamp": 1},
                        {"client_id": "merchant_1", "timestamp": 2},
                        {"client_id": "merchant_1", "timestamp": 3},
                        {"client_id": "merchant_1", "timestamp": 4}
                    ],
                    3,
                    10
                ],
                "expected": [True, True, True, False]
            },
            {
                "name": "Independent clients isolation",
                "input": [
                    [
                        {"client_id": "app_A", "timestamp": 100},
                        {"client_id": "app_B", "timestamp": 100},
                        {"client_id": "app_A", "timestamp": 102},
                        {"client_id": "app_B", "timestamp": 105}
                    ],
                    2,
                    10
                ],
                "expected": [True, True, True, True]
            },
            {
                "name": "Window expiration allows new requests",
                "input": [
                    [
                        {"client_id": "user_x", "timestamp": 10},
                        {"client_id": "user_x", "timestamp": 15},
                        {"client_id": "user_x", "timestamp": 25}
                    ],
                    1,
                    10
                ],
                "expected": [True, False, True]
            }
        ],
        "hidden_test_cases": [
            {
                "name": "Exact boundary timestamp check",
                "input": [
                    [
                        {"client_id": "client_z", "timestamp": 5},
                        {"client_id": "client_z", "timestamp": 15}
                    ],
                    1,
                    10
                ],
                "expected": [True, True]
            },
            {
                "name": "Interleaved clients with rapid requests",
                "input": [
                    [
                        {"client_id": "c1", "timestamp": 1},
                        {"client_id": "c2", "timestamp": 1},
                        {"client_id": "c1", "timestamp": 2},
                        {"client_id": "c1", "timestamp": 3},
                        {"client_id": "c2", "timestamp": 4},
                        {"client_id": "c1", "timestamp": 5},
                        {"client_id": "c2", "timestamp": 6}
                    ],
                    2,
                    5
                ],
                "expected": [True, True, True, False, True, False, True]
            },
            {
                "name": "Empty requests list",
                "input": [[], 5, 10],
                "expected": []
            }
        ],
        "hints": [
            "Use a dictionary mapping client_id to a queue or deque of accepted timestamps.",
            "For each incoming request at time T, purge all timestamps that are <= (T - window_seconds).",
            "If the length of the remaining timestamps is < max_requests, append T and allow the request."
        ]
    },
    {
        "slug": "ecommerce-smart-coupon-engine",
        "title": "E-Commerce Dynamic Coupon & Checkout Pricing Engine",
        "scenario_title": "Black Friday Automated Order Discount Evaluator",
        "difficulty": "Medium",
        "category": "E-Commerce & Business Logic",
        "tags": ["pricing", "business-logic", "coupon-validation", "math"],
        "scenario_description": (
            "You are a Senior Backend Engineer at an enterprise e-commerce platform. "
            "On Black Friday, customers enter various promo codes, but coupons cannot be stacked blindly. "
            "Your engine must evaluate an order cart against candidate coupons, determine which valid coupon "
            "provides the candidate with the highest monetary savings, and compute the clean order totals."
        ),
        "task_description": (
            "Implement calculate_order_total(items, coupons).\n\n"
            "Arguments:\n"
            "- items: list of dicts [{'name': str, 'price': float, 'quantity': int}]\n"
            "- coupons: list of dicts [{'code': str, 'type': str, 'value': float, 'min_spend': float}]\n\n"
            "Coupon Types:\n"
            "1. 'flat': Deducts 'value' dollars if subtotal >= min_spend.\n"
            "2. 'percent': Deducts (value % of subtotal) if subtotal >= min_spend.\n"
            "3. 'bogo': If any single item has quantity >= 2, one unit of that item is discounted (free) up to 'value' cap, if subtotal >= min_spend.\n\n"
            "Rules:\n"
            "- Subtotal is the sum of (price * quantity) for all cart items.\n"
            "- If coupons is empty or no coupon is valid/eligible, applied_coupon is None and discount is 0.0.\n"
            "- If multiple coupons are eligible, select the one that yields the MAXIMUM discount. If tied, pick the one appearing first in the coupons list.\n"
            "- The discount cannot exceed the subtotal (final total cannot drop below 0.0).\n"
            "- Return a dict: {'subtotal': float, 'discount': float, 'final_total': float, 'applied_coupon': str or None}.\n"
            "- Round all float monetary values to 2 decimal places."
        ),
        "constraints": [
            "1 <= len(items) <= 50",
            "0 <= len(coupons) <= 10",
            "price >= 0.0, quantity >= 1",
            "value >= 0.0, min_spend >= 0.0"
        ],
        "examples": [
            {
                "input": "items = [{'name': 'Shoes', 'price': 50.0, 'quantity': 2}], coupons = [{'code': 'SAVE20', 'type': 'flat', 'value': 20.0, 'min_spend': 80.0}, {'code': 'PERCENT15', 'type': 'percent', 'value': 15.0, 'min_spend': 50.0}]",
                "output": "{'subtotal': 100.0, 'discount': 20.0, 'final_total': 80.0, 'applied_coupon': 'SAVE20'}",
                "explanation": "Subtotal = $100. SAVE20 gives $20.0 off. PERCENT15 gives $15.0 off. SAVE20 is picked because $20.0 > $15.0."
            }
        ],
        "starter_code": {
            "python": '''def calculate_order_total(items: list, coupons: list) -> dict:
    """
    Calculate cart subtotal, best eligible coupon discount, and final order total.
    
    :param items: list of dicts [{'name': str, 'price': float, 'quantity': int}]
    :param coupons: list of dicts [{'code': str, 'type': str, 'value': float, 'min_spend': float}]
    :return: dict with keys: 'subtotal', 'discount', 'final_total', 'applied_coupon'
    """
    # TODO: Implement pricing & discount logic
    return {
        "subtotal": 0.0,
        "discount": 0.0,
        "final_total": 0.0,
        "applied_coupon": None
    }
''',
            "javascript": '''function calculate_order_total(items, coupons) {
  // TODO: Implement pricing & discount logic
  return {
    subtotal: 0.0,
    discount: 0.0,
    final_total: 0.0,
    applied_coupon: null
  };
}
'''
        },
        "entry_point": "calculate_order_total",
        "test_cases": [
            {
                "name": "Flat discount vs percentage discount comparison",
                "input": [
                    [{"name": "Laptop", "price": 1000.0, "quantity": 1}],
                    [
                        {"code": "FLAT50", "type": "flat", "value": 50.0, "min_spend": 500.0},
                        {"code": "TENPERCENT", "type": "percent", "value": 10.0, "min_spend": 200.0}
                    ]
                ],
                "expected": {
                    "subtotal": 1000.0,
                    "discount": 100.0,
                    "final_total": 900.0,
                    "applied_coupon": "TENPERCENT"
                }
            },
            {
                "name": "Cart does not meet minimum spend threshold",
                "input": [
                    [{"name": "Book", "price": 15.0, "quantity": 2}],
                    [
                        {"code": "BIGDEAL", "type": "flat", "value": 25.0, "min_spend": 50.0}
                    ]
                ],
                "expected": {
                    "subtotal": 30.0,
                    "discount": 0.0,
                    "final_total": 30.0,
                    "applied_coupon": None
                }
            },
            {
                "name": "BOGO coupon applied for item with quantity >= 2",
                "input": [
                    [
                        {"name": "Coffee Mug", "price": 12.5, "quantity": 3},
                        {"name": "Sticker", "price": 2.5, "quantity": 1}
                    ],
                    [
                        {"code": "BOGOFREE", "type": "bogo", "value": 15.0, "min_spend": 20.0}
                    ]
                ],
                "expected": {
                    "subtotal": 40.0,
                    "discount": 12.5,
                    "final_total": 27.5,
                    "applied_coupon": "BOGOFREE"
                }
            }
        ],
        "hidden_test_cases": [
            {
                "name": "Tie breaker picks first eligible coupon in list",
                "input": [
                    [{"name": "Shirt", "price": 50.0, "quantity": 2}],
                    [
                        {"code": "SAVE10_A", "type": "flat", "value": 10.0, "min_spend": 50.0},
                        {"code": "SAVE10_B", "type": "flat", "value": 10.0, "min_spend": 50.0}
                    ]
                ],
                "expected": {
                    "subtotal": 100.0,
                    "discount": 10.0,
                    "final_total": 90.0,
                    "applied_coupon": "SAVE10_A"
                }
            },
            {
                "name": "Discount capped at subtotal",
                "input": [
                    [{"name": "Pen", "price": 10.0, "quantity": 1}],
                    [{"code": "MEGA50", "type": "flat", "value": 50.0, "min_spend": 5.0}]
                ],
                "expected": {
                    "subtotal": 10.0,
                    "discount": 10.0,
                    "final_total": 0.0,
                    "applied_coupon": "MEGA50"
                }
            },
            {
                "name": "No coupons provided",
                "input": [
                    [{"name": "Keyboard", "price": 89.99, "quantity": 1}],
                    []
                ],
                "expected": {
                    "subtotal": 89.99,
                    "discount": 0.0,
                    "final_total": 89.99,
                    "applied_coupon": None
                }
            }
        ],
        "hints": [
            "Compute subtotal first: sum(p['price'] * p['quantity'] for p in items).",
            "Iterate through coupons, filter out those where subtotal < coupon['min_spend'].",
            "Calculate prospective discount for each coupon type, capping at subtotal.",
            "Keep track of max discount found and corresponding code."
        ]
    },
    {
        "slug": "distributed-task-dag-scheduler",
        "title": "Distributed Pipeline Task Scheduler & Deadlock Detector",
        "scenario_title": "Cloud Data Pipeline Orchestrator (DAG Execution Engine)",
        "difficulty": "Hard",
        "category": "Data Pipelines & Schedulers",
        "tags": ["graph", "topological-sort", "dag", "priority-queue"],
        "scenario_description": (
            "You are a Lead Platform Architect on the Cloud Data Engineering team. "
            "Your distributed ETL pipeline receives workflow jobs composed of multiple dependent tasks. "
            "Tasks have unique IDs, prerequisite dependencies, and priority ratings. "
            "The scheduler must determine a safe execution order such that prerequisites run before dependents. "
            "Whenever multiple tasks are simultaneously ready to run, the task with the HIGHEST priority must execute first "
            "(if tied, sort lexicographically by task ID). If a circular dependency / deadlock exists, return an empty list."
        ),
        "task_description": (
            "Implement schedule_pipeline_tasks(tasks).\n\n"
            "Arguments:\n"
            "- tasks: list of dicts [{'id': str, 'priority': int, 'dependencies': list[str]}]\n\n"
            "Rules:\n"
            "- Each dependency ID in 'dependencies' must complete before this task can execute.\n"
            "- When multiple tasks have all their dependencies satisfied (in-degree = 0):\n"
            "  * Pick the task with the highest 'priority' value.\n"
            "  * If priority is equal, pick the one with lexicographically smaller 'id'.\n"
            "- If circular dependencies exist (deadlock cycle) or if some task cannot be resolved, return [].\n"
            "- Return a list of task IDs in the exact order they should be scheduled."
        ),
        "constraints": [
            "0 <= len(tasks) <= 500",
            "Task IDs are unique non-empty strings",
            "-1000 <= priority <= 1000",
            "Dependencies only reference task IDs present in the task list"
        ],
        "examples": [
            {
                "input": "tasks = [{'id': 'clean', 'priority': 5, 'dependencies': []}, {'id': 'train', 'priority': 10, 'dependencies': ['clean']}, {'id': 'report', 'priority': 2, 'dependencies': ['clean']}]",
                "output": "['clean', 'train', 'report']",
                "explanation": "'clean' has 0 dependencies so it runs first. Then both 'train' (priority 10) and 'report' (priority 2) are ready; 'train' runs before 'report' because of higher priority."
            }
        ],
        "starter_code": {
            "python": '''def schedule_pipeline_tasks(tasks: list) -> list:
    """
    Determine the optimal task execution sequence using priority-aware topological sorting.
    
    :param tasks: list of dicts [{'id': str, 'priority': int, 'dependencies': list[str]}]
    :return: list of task IDs in scheduled order, or [] if cycle/deadlock detected
    """
    # TODO: Implement DAG topological scheduler with priority resolution
    return []
''',
            "javascript": '''function schedule_pipeline_tasks(tasks) {
  // TODO: Implement DAG topological scheduler with priority resolution
  return [];
}
'''
        },
        "entry_point": "schedule_pipeline_tasks",
        "test_cases": [
            {
                "name": "Standard linear pipeline",
                "input": [
                    [
                        {"id": "extract", "priority": 1, "dependencies": []},
                        {"id": "transform", "priority": 1, "dependencies": ["extract"]},
                        {"id": "load", "priority": 1, "dependencies": ["transform"]}
                    ]
                ],
                "expected": ["extract", "transform", "load"]
            },
            {
                "name": "Priority-based tie resolution",
                "input": [
                    [
                        {"id": "start", "priority": 0, "dependencies": []},
                        {"id": "task_low", "priority": 2, "dependencies": ["start"]},
                        {"id": "task_high", "priority": 10, "dependencies": ["start"]}
                    ]
                ],
                "expected": ["start", "task_high", "task_low"]
            },
            {
                "name": "Cycle detection deadlock",
                "input": [
                    [
                        {"id": "A", "priority": 1, "dependencies": ["B"]},
                        {"id": "B", "priority": 1, "dependencies": ["A"]}
                    ]
                ],
                "expected": []
            }
        ],
        "hidden_test_cases": [
            {
                "name": "Lexicographical tie-breaking on equal priority",
                "input": [
                    [
                        {"id": "zeta", "priority": 5, "dependencies": []},
                        {"id": "alpha", "priority": 5, "dependencies": []},
                        {"id": "beta", "priority": 5, "dependencies": []}
                    ]
                ],
                "expected": ["alpha", "beta", "zeta"]
            },
            {
                "name": "Diamond DAG with multiple dependencies",
                "input": [
                    [
                        {"id": "source", "priority": 1, "dependencies": []},
                        {"id": "branch_A", "priority": 8, "dependencies": ["source"]},
                        {"id": "branch_B", "priority": 4, "dependencies": ["source"]},
                        {"id": "sink", "priority": 10, "dependencies": ["branch_A", "branch_B"]}
                    ]
                ],
                "expected": ["source", "branch_A", "branch_B", "sink"]
            },
            {
                "name": "Empty pipeline",
                "input": [[]],
                "expected": []
            }
        ],
        "hints": [
            "Use Kahn's algorithm for topological sorting.",
            "Build an adjacency graph of task -> dependents, and track in-degrees (count of pending prerequisites).",
            "Use a max-heap (or priority queue) sorted by (-priority, task_id) for tasks with in-degree == 0.",
            "If total scheduled tasks != total input tasks, a cycle exists: return []."
        ]
    },
    {
        "slug": "financial-velocity-fraud-detector",
        "title": "Real-Time Financial Transaction Anomaly & Velocity Fraud Detector",
        "scenario_title": "Digital Banking Real-Time Risk & Fraud Scoring Engine",
        "difficulty": "Medium",
        "category": "Security & Anomaly Detection",
        "tags": ["fraud-detection", "sliding-window", "security", "statistics"],
        "scenario_description": (
            "You are a Security Backend Engineer at a digital neo-bank. "
            "Credit card fraud rings frequently test compromised card credentials by firing rapid transactions "
            "or making massive purchases outside the user's normal baseline spend. "
            "Your risk engine must analyze incoming chronological card transactions and flag suspicious activities."
        ),
        "task_description": (
            "Implement detect_fraud_alerts(transactions).\n\n"
            "Arguments:\n"
            "- transactions: list of dicts [{'id': str, 'card_id': str, 'amount': float, 'timestamp': int}]\n"
            "  sorted in ascending chronological order by timestamp.\n\n"
            "Flagging Criteria (A transaction is flagged if ANY of these conditions are met):\n"
            "1. VELOCITY SPIKE: There are strictly MORE than 3 accepted prior transactions for this same card_id "
            "   within the rolling 60-second window (i.e. strictly within [current_timestamp - 60, current_timestamp]).\n"
            "2. AMOUNT ANOMALY: The card has at least 3 previous accepted transactions, and current amount > (3.0 * average_of_all_previous_accepted_amounts for this card).\n\n"
            "Notes:\n"
            "- Flagged transactions are REJECTED (they do not count toward future rolling counts or future average amounts).\n"
            "- Only unflagged (accepted) transactions update the card's history.\n"
            "- Return a list of flagged transaction IDs in the order they were processed."
        ),
        "constraints": [
            "0 <= len(transactions) <= 1000",
            "amount > 0.0",
            "Timestamps are non-decreasing integers",
            "card_id is non-empty string"
        ],
        "examples": [
            {
                "input": "transactions = [{'id': 'tx1', 'card_id': 'c1', 'amount': 10.0, 'timestamp': 10}, {'id': 'tx2', 'card_id': 'c1', 'amount': 10.0, 'timestamp': 20}, {'id': 'tx3', 'card_id': 'c1', 'amount': 10.0, 'timestamp': 30}, {'id': 'tx4', 'card_id': 'c1', 'amount': 10.0, 'timestamp': 40}, {'id': 'tx5', 'card_id': 'c1', 'amount': 10.0, 'timestamp': 50}]",
                "output": "['tx5']",
                "explanation": "At timestamp 50, there are 4 prior accepted transactions in the last 60 seconds (tx1, tx2, tx3, tx4). Because 4 > 3, tx5 is flagged."
            }
        ],
        "starter_code": {
            "python": '''def detect_fraud_alerts(transactions: list) -> list:
    """
    Detect fraudulent transactions using velocity and amount anomaly criteria.
    
    :param transactions: list of dicts [{'id': str, 'card_id': str, 'amount': float, 'timestamp': int}]
    :return: list of flagged transaction IDs
    """
    # TODO: Implement fraud detection heuristics
    flagged = []
    
    return flagged
''',
            "javascript": '''function detect_fraud_alerts(transactions) {
  // TODO: Implement fraud detection heuristics
  const flagged = [];

  return flagged;
}
'''
        },
        "entry_point": "detect_fraud_alerts",
        "test_cases": [
            {
                "name": "Velocity limit threshold test",
                "input": [
                    [
                        {"id": "t1", "card_id": "card_1", "amount": 25.0, "timestamp": 5},
                        {"id": "t2", "card_id": "card_1", "amount": 25.0, "timestamp": 15},
                        {"id": "t3", "card_id": "card_1", "amount": 25.0, "timestamp": 25},
                        {"id": "t4", "card_id": "card_1", "amount": 25.0, "timestamp": 35},
                        {"id": "t5", "card_id": "card_1", "amount": 25.0, "timestamp": 45}
                    ]
                ],
                "expected": ["t5"]
            },
            {
                "name": "Amount anomaly after baseline history",
                "input": [
                    [
                        {"id": "a1", "card_id": "card_99", "amount": 10.0, "timestamp": 100},
                        {"id": "a2", "card_id": "card_99", "amount": 12.0, "timestamp": 200},
                        {"id": "a3", "card_id": "card_99", "amount": 8.0, "timestamp": 300},
                        {"id": "a4", "card_id": "card_99", "amount": 150.0, "timestamp": 400}
                    ]
                ],
                "expected": ["a4"]
            },
            {
                "name": "Normal transactions with no fraud alerts",
                "input": [
                    [
                        {"id": "ok1", "card_id": "c_A", "amount": 20.0, "timestamp": 10},
                        {"id": "ok2", "card_id": "c_B", "amount": 50.0, "timestamp": 20},
                        {"id": "ok3", "card_id": "c_A", "amount": 25.0, "timestamp": 80}
                    ]
                ],
                "expected": []
            }
        ],
        "hidden_test_cases": [
            {
                "name": "Flagged transaction does not inflate baseline average for next transaction",
                "input": [
                    [
                        {"id": "x1", "card_id": "c_1", "amount": 10.0, "timestamp": 100},
                        {"id": "x2", "card_id": "c_1", "amount": 10.0, "timestamp": 200},
                        {"id": "x3", "card_id": "c_1", "amount": 10.0, "timestamp": 300},
                        {"id": "x4", "card_id": "c_1", "amount": 100.0, "timestamp": 400},
                        {"id": "x5", "card_id": "c_1", "amount": 50.0, "timestamp": 500}
                    ]
                ],
                "expected": ["x4", "x5"]
            },
            {
                "name": "Multiple cards concurrently processed",
                "input": [
                    [
                        {"id": "m1", "card_id": "c1", "amount": 10.0, "timestamp": 1},
                        {"id": "m2", "card_id": "c2", "amount": 10.0, "timestamp": 2},
                        {"id": "m3", "card_id": "c1", "amount": 10.0, "timestamp": 3},
                        {"id": "m4", "card_id": "c2", "amount": 10.0, "timestamp": 4},
                        {"id": "m5", "card_id": "c1", "amount": 10.0, "timestamp": 5},
                        {"id": "m6", "card_id": "c2", "amount": 10.0, "timestamp": 6},
                        {"id": "m7", "card_id": "c1", "amount": 10.0, "timestamp": 7},
                        {"id": "m8", "card_id": "c1", "amount": 10.0, "timestamp": 8}
                    ]
                ],
                "expected": ["m8"]
            }
        ],
        "hints": [
            "Maintain per-card state: a list of accepted timestamps and a list of accepted amounts.",
            "For velocity: count accepted timestamps where (current_ts - 60) <= ts <= current_ts.",
            "For amount: check if len(amounts) >= 3 and current_amount > 3.0 * (sum(amounts) / len(amounts)).",
            "If flagged, append tx['id'] to result and DO NOT append to card's accepted state."
        ]
    },
    {
        "slug": "lru-ttl-cache-simulator",
        "title": "Edge Key-Value Cache with LRU & TTL Expiration",
        "scenario_title": "Global Edge CDN In-Memory Caching Subsystem",
        "difficulty": "Hard",
        "category": "Caching & Memory Management",
        "tags": ["lru-cache", "ttl", "memory-management", "hash-table"],
        "scenario_description": (
            "You are a Senior Systems Engineer at an Edge Content Delivery Network (CDN). "
            "To minimize latencies for origin servers, edge proxy nodes hold cached responses in RAM. "
            "Because RAM is strictly bounded, the cache must evict entries based on capacity (Least Recently Used), "
            "while simultaneously respecting per-entry Time-To-Live (TTL) expiration timestamps."
        ),
        "task_description": (
            "Implement execute_cache_stream(capacity, operations).\n\n"
            "Arguments:\n"
            "- capacity: int (maximum number of non-expired keys allowed in cache).\n"
            "- operations: list of dicts:\n"
            "  * {'op': 'set', 'key': str, 'value': Any, 'timestamp': int, 'ttl': int}\n"
            "  * {'op': 'get', 'key': str, 'timestamp': int}\n\n"
            "Rules:\n"
            "- An entry expires if query_timestamp >= (creation_timestamp + ttl). Expired entries return None on get.\n"
            "- 'set' updates existing key or creates new. A successful set resets access order to most recently used.\n"
            "- When inserting a new key and non-expired keys count == capacity, evict the LEAST RECENTLY USED non-expired key.\n"
            "- 'get' operation checks if key exists and has not expired:\n"
            "  * If valid, updates that key as Most Recently Used and records value in outputs.\n"
            "  * If missing or expired, records None in outputs (does not modify LRU order).\n"
            "- Return a list of all output values produced by 'get' operations in execution sequence."
        ),
        "constraints": [
            "1 <= capacity <= 100",
            "1 <= len(operations) <= 500",
            "Timestamps are non-decreasing integers",
            "ttl >= 1"
        ],
        "examples": [
            {
                "input": "capacity = 2, operations = [{'op': 'set', 'key': 'k1', 'value': 'A', 'timestamp': 10, 'ttl': 50}, {'op': 'set', 'key': 'k2', 'value': 'B', 'timestamp': 20, 'ttl': 50}, {'op': 'get', 'key': 'k1', 'timestamp': 25}, {'op': 'set', 'key': 'k3', 'value': 'C', 'timestamp': 30, 'ttl': 50}, {'op': 'get', 'key': 'k2', 'timestamp': 35}]",
                "output": "['A', None]",
                "explanation": "At timestamp 25, get('k1') succeeds and marks k1 as recently used. At timestamp 30, k3 is added; k2 is evicted as LRU. Therefore get('k2') at timestamp 35 returns None."
            }
        ],
        "starter_code": {
            "python": '''def execute_cache_stream(capacity: int, operations: list) -> list:
    """
    Simulate an in-memory LRU cache with TTL expiration.
    
    :param capacity: maximum number of active cache entries
    :param operations: list of 'set' and 'get' operation dictionaries
    :return: list of outputs for each 'get' operation
    """
    # TODO: Implement LRU + TTL cache simulation
    results = []
    
    return results
''',
            "javascript": '''function execute_cache_stream(capacity, operations) {
  // TODO: Implement LRU + TTL cache simulation
  const results = [];

  return results;
}
'''
        },
        "entry_point": "execute_cache_stream",
        "test_cases": [
            {
                "name": "Basic LRU eviction test",
                "input": [
                    2,
                    [
                        {"op": "set", "key": "a", "value": 1, "timestamp": 1, "ttl": 100},
                        {"op": "set", "key": "b", "value": 2, "timestamp": 2, "ttl": 100},
                        {"op": "get", "key": "a", "timestamp": 3},
                        {"op": "set", "key": "c", "value": 3, "timestamp": 4, "ttl": 100},
                        {"op": "get", "key": "b", "timestamp": 5},
                        {"op": "get", "key": "a", "timestamp": 6}
                    ]
                ],
                "expected": [1, None, 1]
            },
            {
                "name": "TTL expiration test",
                "input": [
                    2,
                    [
                        {"op": "set", "key": "token", "value": "xyz", "timestamp": 10, "ttl": 15},
                        {"op": "get", "key": "token", "timestamp": 20},
                        {"op": "get", "key": "token", "timestamp": 25}
                    ]
                ],
                "expected": ["xyz", None]
            }
        ],
        "hidden_test_cases": [
            {
                "name": "Expired keys should be purged before evicting active keys",
                "input": [
                    2,
                    [
                        {"op": "set", "key": "k1", "value": "expired_soon", "timestamp": 1, "ttl": 5},
                        {"op": "set", "key": "k2", "value": "long_lived", "timestamp": 2, "ttl": 100},
                        {"op": "set", "key": "k3", "value": "fresh", "timestamp": 10, "ttl": 100},
                        {"op": "get", "key": "k2", "timestamp": 11},
                        {"op": "get", "key": "k1", "timestamp": 12}
                    ]
                ],
                "expected": ["long_lived", None]
            },
            {
                "name": "Updating existing key resets value and TTL",
                "input": [
                    1,
                    [
                        {"op": "set", "key": "k", "value": 100, "timestamp": 10, "ttl": 10},
                        {"op": "set", "key": "k", "value": 200, "timestamp": 15, "ttl": 20},
                        {"op": "get", "key": "k", "timestamp": 25}
                    ]
                ],
                "expected": [200]
            }
        ],
        "hints": [
            "You can use an OrderedDict in Python where key order represents access history.",
            "Store a tuple of (value, expiry_timestamp) for each key.",
            "Before setting a new key, clean up any expired entries. If still at capacity, popitem(last=False).",
            "On get, if expired, delete key and return None; otherwise move_to_end(key) and return value."
        ]
    },
    {
        "slug": "log-pattern-clusterer",
        "title": "Incident Log Template Normalization & Pattern Clusterer",
        "scenario_title": "Microservices Fleet Observability & SRE Incident Classifier",
        "difficulty": "Easy",
        "category": "Cloud Infrastructure & Logging",
        "tags": ["regex", "string-parsing", "observability", "clustering"],
        "scenario_description": (
            "You are a Site Reliability Engineer (SRE) managing hundreds of distributed microservices. "
            "When an outage occurs, millions of log lines flood the monitoring cluster. "
            "Logs contain identical structural templates but different dynamic variables (IP addresses, UUIDs, numeric IDs). "
            "To group similar crashes, your telemetry parser must replace dynamic tokens with standardized placeholders "
            "and compute the frequency of each error signature."
        ),
        "task_description": (
            "Implement cluster_incident_logs(logs).\n\n"
            "Arguments:\n"
            "- logs: list of raw log strings.\n\n"
            "Normalization Rules (Apply in this exact order):\n"
            "1. IPv4 Addresses (e.g., '192.168.1.5' or '10.0.0.1'): Replace with '<IP>'. (4 octets of 1-3 digits separated by dots).\n"
            "2. Hexadecimal UUIDs (e.g., '550e8400-e29b-41d4-a716-446655440000'): Replace with '<UUID>'. (8-4-4-4-12 hex format).\n"
            "3. Numeric IDs (sequences of 1 or more digits): Replace with '<NUM>'.\n\n"
            "Return Value:\n"
            "- A dict mapping normalized template string to its occurrence count in the input logs.\n"
            "- Example: {'Failed connection to <IP> after <NUM> attempts': 2}"
        ),
        "constraints": [
            "0 <= len(logs) <= 1000",
            "Log strings length <= 500 characters",
            "Case-insensitive matching for UUIDs"
        ],
        "examples": [
            {
                "input": "logs = ['Connection failed to 192.168.1.1 on port 8080', 'Connection failed to 10.0.0.5 on port 8080']",
                "output": "{'Connection failed to <IP> on port <NUM>': 2}",
                "explanation": "Both logs normalize to 'Connection failed to <IP> on port <NUM>'."
            }
        ],
        "starter_code": {
            "python": '''import re

def cluster_incident_logs(logs: list) -> dict:
    """
    Normalize dynamic tokens in incident logs and cluster by signature.
    
    :param logs: list of raw log strings
    :return: dict mapping normalized template to frequency count
    """
    # TODO: Implement regex normalization and aggregation
    clusters = {}
    
    return clusters
''',
            "javascript": '''function cluster_incident_logs(logs) {
  // TODO: Implement regex normalization and aggregation
  const clusters = {};

  return clusters;
}
'''
        },
        "entry_point": "cluster_incident_logs",
        "test_cases": [
            {
                "name": "Standard IP and port normalization",
                "input": [
                    [
                        "DB timeout connecting to 172.16.0.4 on port 5432",
                        "DB timeout connecting to 172.16.0.9 on port 5432",
                        "DB timeout connecting to 172.16.0.9 on port 3306"
                    ]
                ],
                "expected": {
                    "DB timeout connecting to <IP> on port <NUM>": 3
                }
            },
            {
                "name": "UUID session token normalization",
                "input": [
                    [
                        "Session 123e4567-e89b-12d3-a456-426614174000 expired",
                        "Session 987fcdeb-51a2-43f7-9012-3456789abcde expired"
                    ]
                ],
                "expected": {
                    "Session <UUID> expired": 2
                }
            }
        ],
        "hidden_test_cases": [
            {
                "name": "Mixed patterns with order precedence",
                "input": [
                    [
                        "Host 10.1.2.3 assigned worker 100 with job 00000000-0000-0000-0000-000000000001",
                        "Server rebooted"
                    ]
                ],
                "expected": {
                    "Host <IP> assigned worker <NUM> with job <UUID>": 1,
                    "Server rebooted": 1
                }
            },
            {
                "name": "Empty logs array",
                "input": [[]],
                "expected": {}
            }
        ],
        "hints": [
            "Use re.sub with regex: r'\\b(?:\\d{1,3}\\.){3}\\d{1,3}\\b' for IPs.",
            "Use r'\\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\\b' for UUIDs.",
            "Use r'\\b\\d+\\b' for numbers, making sure to apply this AFTER UUIDs and IPs so internal digits aren't split prematurely.",
            "Use collections.Counter or standard dict to count frequencies."
        ]
    }
]


def seed_coding_questions_if_empty(db):
    """Upsert the DAA catalog and retire legacy seeded questions without deleting history."""
    from app.models.coding import CodingQuestion

    with _coding_question_seed_lock:
        legacy_slugs = {item["slug"] for item in LEGACY_SCENARIO_CODING_QUESTIONS}
        for question in db.query(CodingQuestion).filter(CodingQuestion.slug.in_(legacy_slugs)).all():
            question.is_active = False

        fields = (
            "title",
            "scenario_title",
            "scenario_description",
            "task_description",
            "difficulty",
            "category",
            "tags",
            "constraints",
            "examples",
            "starter_code",
            "test_cases",
            "hidden_test_cases",
            "hints",
            "entry_point",
        )
        for item in DAA_SCENARIO_CODING_QUESTIONS:
            question = db.query(CodingQuestion).filter(CodingQuestion.slug == item["slug"]).first()
            if question is None:
                question = CodingQuestion(slug=item["slug"])
                db.add(question)
            for field in fields:
                setattr(question, field, item[field])
            question.is_active = True

        db.commit()
