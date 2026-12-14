import re
from typing import List, Dict, Any, Optional


def sanitize_topic_name(topic: str, subject_code: str = "") -> str:
    """
    Sanitizes raw extracted topic strings:
    - Strips non-printable unicode, bullets (\\uf0b7, \\u25b6, etc.), arrow symbols, and replacement characters.
    - Strips code comment syntax, delimiters, colons, numbers at beginning/end.
    - Strips noisy prefix phrases like 'Definition of', 'Introduction to', 'Unit 1:', etc.
    - Filters out junk fragments ('Here', 'Advantages:', 'Pictorial Presentation', etc.).
    """
    if not topic:
        sub_defaults = {
            "cn": "Computer Networks Architecture",
            "daa": "Algorithm Analysis & Design",
            "se": "Software Engineering Principles",
            "wt": "Web Application Architecture",
        }
        return sub_defaults.get(subject_code.lower(), "Core Principles")

    # 1. Strip non-printable / private use / bullet unicode characters
    cleaned = re.sub(r"[\uf000-\uf8ff\u25a0-\u25ff\u2022\u2023\u25e6\u2794\u27a1\ufffd\x00-\x1f\x7f-\x9f]", " ", topic)

    # 2. Strip code comments, delimiters, colons, arrows, numbers at beginning
    cleaned = re.sub(r"^[/\*\#\-\s\d\.\,\:\;\(\)\[\]\|><=\+]+", "", cleaned)
    cleaned = re.sub(r"[/\*\#\-\s\:\;\(\)\[\]\|><=\+]+$", "", cleaned)

    # 3. Strip noisy prefix phrases
    cleaned = re.sub(
        r"^(?:definition\s+of|introduction\s+to|overview\s+of|basics\s+of|concept\s+of|notes\s+on|understanding\s+|study\s+of|what\s+is\s+)\s*",
        "",
        cleaned,
        flags=re.IGNORECASE
    )
    cleaned = re.sub(
        r"^(?:unit\s*[-_]?\s*\d+|chapter\s*[-_]?\s*\d+|module\s*[-_]?\s*\d+)\s*[:\.\-]?\s*",
        "",
        cleaned,
        flags=re.IGNORECASE
    )

    # 4. Remove trailing colons, semicolons, brackets
    cleaned = cleaned.strip(" :;,.-_#*()[]{}<>")

    # 5. Collapse multiple spaces
    cleaned = re.sub(r"\s+", " ", cleaned).strip()

    # 6. Reject junk fragments that aren't valid concepts
    junk_words = {
        "here", "advantages", "disadvantages", "description", "example", "examples",
        "features", "characteristics", "work product", "domains", "deployment",
        "method a", "method b", "base case", "in this protocol", "pictorial presentation",
        "start recursion", "open", "for i", "variable", "expression", "general",
        "disadvantages of stop and wait protocol", "flow diagram", "importance of acks",
        "importance of naks"
    }

    if not cleaned or len(cleaned) < 3 or cleaned.lower() in junk_words or cleaned.startswith("//") or cleaned.startswith("<"):
        sub_defaults = {
            "cn": "Computer Networks Architecture",
            "daa": "Algorithm Analysis & Design",
            "se": "Software Engineering Principles",
            "wt": "Web Application Architecture",
        }
        return sub_defaults.get(subject_code.lower(), "Core Principles")

    return cleaned


class SemanticChunker:
    """
    Semantic text chunker with domain-specific topic tagging.
    Preserves sentence and paragraph boundaries to retain complete cognitive concepts.
    """

    DOMAIN_TOPIC_RULES = {
        "cn": [
            ("OSI Reference Model", [r"\bosi\b", r"open systems interconnection", r"7 layers?", r"seven layers?"]),
            ("TCP/IP Protocol Suite", [r"\btcp/ip\b", r"\btcp\b", r"transmission control protocol", r"three-way handshake", r"flow control", r"congestion control"]),
            ("UDP Protocol & Datagrams", [r"\budp\b", r"user datagram protocol", r"connectionless"]),
            ("Routing & Forwarding", [r"\brouting\b", r"router", r"routing algorithm", r"distance vector", r"link state", r"\bospf\b", r"\bbgp\b"]),
            ("IP Addressing & Subnetting", [r"\bipv4\b", r"\bipv6\b", r"subnetting", r"ip address", r"cidr", r"subnet mask"]),
            ("Flow Control & Sliding Window", [r"stop and wait", r"sliding window", r"go-back-n", r"selective repeat", r"flow control", r"\back\b", r"\bnak\b", r"acknowledg(?:e)?ments?", r"sequence numbers?", r"sender", r"receiver"]),
            ("Medium Access Control & CSMA/CD", [r"\bmac\b", r"\baloha\b", r"\bcsma\b", r"csma/cd", r"carrier sense", r"collision detection", r"multiple access"]),
            ("Data Link Layer & Error Detection", [r"data link", r"mac address", r"framing", r"error detection", r"\bcrc\b", r"parity", r"checksum", r"\barp\b"]),
            ("Connecting Devices & Topologies", [r"connecting devices?", r"switch", r"hub", r"bridge", r"gateway", r"topology", r"star topology", r"mesh topology"]),
            ("Application Layer Protocols", [r"\bhttp\b", r"\bhttps\b", r"\bdns\b", r"\bdhcp\b", r"\bftp\b", r"\bsmtp\b", r"application layer"]),
            ("Physical Layer & Transmission", [r"physical layer", r"transmission media", r"bandwidth", r"multiplexing", r"fiber optics", r"guided media"]),
        ],
        "daa": [
            ("Divide and Conquer", [r"divide and conquer", r"merge sort", r"quick sort", r"binary search", r"partitioning"]),
            ("Greedy Algorithms", [r"greedy", r"fractional knapsack", r"huffman", r"kruskal", r"prim"]),
            ("Dynamic Programming", [r"dynamic programming", r"memoization", r"tabulation", r"longest common subsequence", r"\blcs\b", r"matrix chain", r"0/1 knapsack"]),
            ("Graph Algorithms & Shortest Path", [r"graph", r"\bbfs\b", r"\bdfs\b", r"dijkstra", r"bellman-ford", r"shortest path", r"topological sort"]),
            ("Backtracking & Branch and Bound", [r"backtracking", r"n-queens", r"branch and bound", r"hamiltonian", r"graph coloring"]),
            ("Asymptotic Complexity & Recurrences", [r"time complexity", r"space complexity", r"big-o", r"theta", r"omega", r"recurrence", r"master theorem"]),
            ("Tree Structures & Heaps", [r"binary tree", r"binary search tree", r"\bbst\b", r"\bavl\b", r"red-black", r"heap", r"priority queue"]),
        ],
        "se": [
            ("SDLC & Process Models", [r"sdlc", r"waterfall", r"spiral model", r"software process", r"agile", r"scrum", r"kanban", r"iterative"]),
            ("Requirements Engineering", [r"requirements?", r"\bsrs\b", r"functional requirements?", r"non-functional requirements?", r"elicitation", r"feasibility"]),
            ("UML & System Modeling", [r"\buml\b", r"use case", r"class diagram", r"sequence diagram", r"activity diagram", r"conceptual model", r"behavioral diagram"]),
            ("Software Architecture & Design", [r"software architecture", r"design patterns?", r"coupling", r"cohesion", r"modularity", r"mvc", r"microservices"]),
            ("Software Testing & Quality", [r"testing", r"unit test", r"integration test", r"white box", r"black box", r"qa", r"verification", r"validation"]),
            ("Maintenance & Project Management", [r"maintenance", r"version control", r"git", r"risk management", r"cost estimation", r"cocomo", r"devops", r"ci/cd"]),
            ("Software Engineering Principles", [r"software engineering", r"software crisis", r"software characteristics", r"engineering principles"]),
        ],
        "wt": [
            ("Node.js & Server-Side Architecture", [r"node\.?js", r"npm", r"event loop", r"asynchronous", r"fs module", r"server-side", r"runtime"]),
            ("Express.js & Middleware", [r"express\.?js", r"express", r"middleware", r"routing", r"app\.get", r"app\.post", r"rest api", r"http methods"]),
            ("Asynchronous JS & Promises", [r"promises?", r"async/await", r"callback", r"event-driven", r"promise chaining", r"event loop"]),
            ("Cookies, Sessions & CORS", [r"cookie", r"session", r"\bcors\b", r"cross-origin", r"authentication", r"\bjwt\b", r"token"]),
            ("MongoDB & Databases", [r"mongodb", r"mongoose", r"nosql", r"collection", r"document database", r"crud"]),
            ("Frontend DOM & Web Technologies", [r"html", r"css", r"javascript", r"dom", r"react", r"event handling", r"browser"]),
        ],
    }

    def __init__(self, target_chunk_size: int = 500, chunk_overlap: int = 80):
        self.target_chunk_size = target_chunk_size
        self.chunk_overlap = chunk_overlap

    def detect_topic(self, text: str, subject_code: str) -> str:
        """Heuristically tags the dominant technical topic within a chunk."""
        lower_sub = subject_code.lower()
        rules = self.DOMAIN_TOPIC_RULES.get(lower_sub, [])
        lower_text = text.lower()

        # Score matching rules based on number of pattern matches
        best_topic = None
        best_score = 0
        for topic_name, patterns in rules:
            score = 0
            for pat in patterns:
                if re.search(pat, lower_text):
                    score += 1
            if score > best_score:
                best_score = score
                best_topic = topic_name

        if best_topic and best_score > 0:
            return sanitize_topic_name(best_topic, subject_code)

        # Admin-created subjects often begin with a short, period-terminated heading.
        sentences = self.split_into_sentences(text)
        if sentences:
            first_sentence = sentences[0].strip()
            title_words = re.findall(r"[A-Za-z0-9]+", first_sentence)
            is_title_case = bool(title_words) and all(
                word.isupper() or (word[0].isupper() and word[1:].islower())
                for word in title_words
            )
            if first_sentence.endswith(".") and len(title_words) <= 6 and is_title_case:
                candidate = sanitize_topic_name(first_sentence, subject_code)
                if 3 <= len(candidate) <= 40 and not candidate.endswith("Principles"):
                    return candidate

        # Fallback: check first heading or title-like line
        lines = [l.strip() for l in text.split("\n") if l.strip()]
        for line in lines:
            if re.match(
                r"^(?:unit|chapter|module)\s*[-_ ]*\s*(?:\d+|[ivxlcdm]+)$",
                line,
                re.IGNORECASE,
            ):
                continue
            if len(line) < 50 and not re.search(r"[.!?;:]$", line):
                candidate = sanitize_topic_name(line, subject_code)
                if 3 <= len(candidate) <= 40 and not candidate.endswith("Principles"):
                    if candidate.isupper() and len(candidate.split()) > 1:
                        candidate = candidate.title()
                    return candidate

        sub_defaults = {
            "cn": "Computer Networks Architecture",
            "daa": "Algorithm Analysis & Design",
            "se": "Software Engineering Principles",
            "wt": "Web Application Architecture",
        }
        return sub_defaults.get(lower_sub, f"{subject_code.upper()} General")

    def split_into_sentences(self, text: str) -> List[str]:
        """Splits raw text into natural sentence/paragraph units."""
        text = text.replace("\r\n", "\n").replace("\r", "\n")
        raw_units = re.split(r"(?<=[.?!;])\s+|\n+", text)
        sentences = []
        for unit in raw_units:
            clean = unit.strip()
            if clean:
                sentences.append(clean)
        return sentences

    @staticmethod
    def detect_heading(text: str) -> Optional[str]:
        """Retain the section heading associated with a chunk when one is present."""
        for line in (text or "").splitlines():
            heading = re.sub(r"^\s{0,3}#{1,6}\s*", "", line).strip()
            if not heading or re.match(
                r"^(?:unit|chapter|module)\s*[-_ ]*\s*(?:\d+|[ivxlcdm]+)$",
                heading,
                re.IGNORECASE,
            ):
                continue
            words = re.findall(r"[A-Za-z0-9]+", heading)
            is_title_case = bool(words) and all(
                word.isupper() or (word[0].isupper() and word[1:].islower())
                for word in words
            )
            if len(heading) <= 100 and (
                (
                    not re.search(r"[.!?;:]$", heading)
                    and len(words) <= 10
                )
                or (heading.endswith(".") and len(words) <= 8 and is_title_case)
            ):
                if heading.isupper() and len(heading.split()) > 1:
                    heading = heading.title()
                return heading.rstrip(" :")
        return None

    def chunk_document(
        self,
        text: str,
        subject_code: str,
        document_id: Optional[int] = None,
        source_name: str = "",
        unit_number: Optional[int] = None,
    ) -> List[Dict[str, Any]]:
        """
        Chunks document text into semantic windows with overlap and topic tagging.
        Returns list of structured chunk dicts.
        """
        sentences = self.split_into_sentences(text)
        if not sentences:
            return []

        chunks = []
        current_chunk_sentences: List[str] = []
        current_length = 0
        chunk_idx = 0
        active_heading: Optional[str] = None

        for sentence in sentences:
            sentence_heading = self.detect_heading(sentence)
            sent_len = len(sentence)
            if (current_length + sent_len) > self.target_chunk_size and current_chunk_sentences:
                chunk_text = "\n".join(current_chunk_sentences).strip()
                topic = self.detect_topic(chunk_text, subject_code)
                heading = self.detect_heading(chunk_text) or active_heading
                if not self.DOMAIN_TOPIC_RULES.get(subject_code.lower()) and heading:
                    topic = heading
                chunks.append({
                    "chunk_index": chunk_idx,
                    "content": chunk_text,
                    "topic": topic,
                    "char_count": len(chunk_text),
                    "word_count": len(chunk_text.split()),
                    "metadata": {
                        "document_id": document_id,
                        "source_id": document_id,
                        "unit_number": unit_number,
                        "subject": subject_code.upper(),
                        "topic": topic,
                        "heading": heading,
                        "source": source_name,
                        "chunk_id": chunk_idx,
                    }
                })
                chunk_idx += 1

                overlap_sentences = []
                overlap_len = 0
                for s in reversed(current_chunk_sentences):
                    if (overlap_len + len(s)) <= self.chunk_overlap:
                        overlap_sentences.insert(0, s)
                        overlap_len += len(s)
                    else:
                        break
                current_chunk_sentences = overlap_sentences + [sentence]
                current_length = sum(len(s) for s in current_chunk_sentences)
                if sentence_heading:
                    active_heading = sentence_heading
            else:
                current_chunk_sentences.append(sentence)
                current_length += sent_len
                if sentence_heading:
                    active_heading = sentence_heading

        # Final residual chunk
        if current_chunk_sentences:
            chunk_text = "\n".join(current_chunk_sentences).strip()
            if len(chunk_text) > 30:
                topic = self.detect_topic(chunk_text, subject_code)
                heading = self.detect_heading(chunk_text) or active_heading
                if not self.DOMAIN_TOPIC_RULES.get(subject_code.lower()) and heading:
                    topic = heading
                chunks.append({
                    "chunk_index": chunk_idx,
                    "content": chunk_text,
                    "topic": topic,
                    "char_count": len(chunk_text),
                    "word_count": len(chunk_text.split()),
                    "metadata": {
                        "document_id": document_id,
                        "source_id": document_id,
                        "unit_number": unit_number,
                        "subject": subject_code.upper(),
                        "topic": topic,
                        "heading": heading,
                        "source": source_name,
                        "chunk_id": chunk_idx,
                    }
                })

        return chunks
