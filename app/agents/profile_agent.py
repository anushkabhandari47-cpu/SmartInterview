import re
from datetime import datetime
from typing import Dict, List, Any, Optional, Tuple
from sqlalchemy.orm import Session

from app.models.candidate import CandidateProfile
from app.models.subject import Subject


class ProfileAgent:
    """
    Profile Agent: First of the six core logical agents in SmartInterview.
    
    Responsibilities & Decisions:
    1. Extracts candidate contact information, education, experience, and categorized skills.
    2. Dynamically aligns candidate profile with SmartInterview's internal knowledge domains (CN, DAA, SE, WT, etc.).
    3. Calculates profile completeness score (0-100%) and diagnostic feedback.
    4. Formulates initial planning directives for the Interview Planning Agent.
    """

    # Skill Taxonomy mapped across technical domains
    SKILL_TAXONOMY = {
        "programming_languages": [
            "python", "javascript", "typescript", "java", "c++", "c", "c#", "golang", "go",
            "rust", "ruby", "php", "scala", "kotlin", "swift", "sql", "r", "bash", "shell"
        ],
        "web_technologies": [
            "react", "react.js", "node.js", "nodejs", "express", "express.js", "next.js",
            "vue", "angular", "fastapi", "flask", "django", "html", "html5", "css", "css3",
            "tailwind", "bootstrap", "rest", "restful", "rest api", "graphql", "cors",
            "cookies", "sessions", "jwt", "mongodb", "postgresql", "mysql", "redis"
        ],
        "computer_networks": [
            "computer networks", "networking", "osi model", "osi", "tcp/ip", "tcp", "udp",
            "dns", "http", "https", "dhcp", "arp", "icmp", "routing", "routers", "switches",
            "switching", "subnetting", "ip addressing", "ipv4", "ipv6", "firewalls", "nat",
            "wireshark", "socket programming", "network topologies"
        ],
        "data_structures_algorithms": [
            "data structures", "algorithms", "dsa", "arrays", "linked lists", "stacks",
            "queues", "trees", "binary search tree", "bst", "heaps", "graphs",
            "dynamic programming", "dp", "greedy algorithms", "recursion", "backtracking",
            "divide and conquer", "sorting", "searching", "dijkstra", "bfs", "dfs",
            "time complexity", "space complexity", "asymptotic analysis"
        ],
        "software_engineering": [
            "software engineering", "sdlc", "agile", "scrum", "kanban", "waterfall",
            "requirements engineering", "uml", "use case", "class diagram", "design patterns",
            "system design", "microservices", "git", "github", "gitlab", "ci/cd",
            "unit testing", "test driven development", "tdd", "docker", "kubernetes"
        ],
        "operating_systems_and_dbms": [
            "operating systems", "os", "linux", "unix", "processes", "threads",
            "multithreading", "deadlock", "virtual memory", "paging", "scheduling",
            "file systems", "dbms", "database management", "rdbms", "normalization",
            "indexing", "b-trees", "acid", "transactions", "nosql"
        ],
    }

    # Subject mapping dictionary to map internal knowledge subjects to keywords
    SUBJECT_KEYWORD_MAP = {
        "cn": ["computer networks", "osi", "tcp", "udp", "routing", "ip", "dns", "subnetting", "network", "socket"],
        "daa": ["algorithms", "data structures", "dsa", "dynamic programming", "trees", "graphs", "greedy", "sorting", "searching", "complexity"],
        "se": ["software engineering", "sdlc", "agile", "scrum", "uml", "requirements", "design patterns", "testing", "git"],
        "wt": ["web technologies", "react", "node", "express", "javascript", "html", "css", "mongodb", "rest", "cookies", "sessions"],
        "dbms": ["dbms", "sql", "normalization", "acid", "transactions", "indexing", "relational", "database"],
        "os": ["operating systems", "linux", "process", "thread", "deadlock", "paging", "memory management", "scheduling"],
    }

    def __init__(self, db: Optional[Session] = None):
        self.db = db

    def extract_name(self, text: str) -> str:
        """Heuristic name extraction from top resume lines."""
        lines = [line.strip() for line in text.split("\n") if line.strip()]
        for line in lines[:8]:
            # Filter out common resume headers and keywords
            if any(kw in line.lower() for kw in [
                "resume", "curriculum", "vitae", "profile", "contact", "email",
                "phone", "http", "linkedin", "github", "portfolio", "summary"
            ]):
                continue
            # Candidate name is usually 2 to 4 words, primarily alphabetic
            words = line.split()
            if 2 <= len(words) <= 4 and all(re.match(r"^[A-Za-z\.\'-]+$", w) for w in words):
                return line.title()
        return "Candidate"

    def extract_email(self, text: str) -> Optional[str]:
        """Extracts candidate email via regex."""
        match = re.search(r"[\w\.\+-]+@[\w\.-]+\.[a-zA-Z]{2,}", text)
        return match.group(0).lower() if match else None

    def extract_phone(self, text: str) -> Optional[str]:
        """Extracts candidate phone number via regex."""
        match = re.search(r"(?:\+?\d{1,3}[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}", text)
        if match:
            return match.group(0).strip()
        # Alternative 10-digit Indian/global pattern
        match2 = re.search(r"(?:\+91[\-\s]?)?[6-9]\d{9}", text)
        return match2.group(0).strip() if match2 else None

    def extract_education(self, text: str) -> str:
        """Extracts educational qualification, degree, and graduation metrics."""
        degrees = [
            "B.Tech", "Bachelor of Technology", "B.E.", "Bachelor of Engineering",
            "M.Tech", "Master of Technology", "M.S.", "Master of Science",
            "B.S.", "Bachelor of Science", "BCA", "MCA", "B.Sc", "M.Sc", "Ph.D", "Diploma"
        ]
        found_degrees = []
        lower_text = text.lower()
        for deg in degrees:
            deg_escaped = re.escape(deg.lower()).replace(r"\.", r"\.?")
            pattern = rf"(?:^|\s|\b){deg_escaped}(?:\s|\b|$|[,;:\-])"
            if re.search(pattern, lower_text, re.IGNORECASE):
                found_degrees.append(deg)

        # Extract CGPA / Percentage
        gpa_match = re.search(r"(?:cgpa|gpa|percentage)[:\s]+([0-9\.]+(?:\s*(?:/10|/4|%))?)", text, re.IGNORECASE)
        gpa_str = f" (Score: {gpa_match.group(1)})" if gpa_match else ""

        # Extract Graduation Year
        year_match = re.search(r"\b(20[1-3][0-9])\b", text)
        year_str = f" - Class of {year_match.group(1)}" if year_match else ""

        if found_degrees:
            return f"{found_degrees[0]}{gpa_str}{year_str}"
        return "Technical Degree"

    def extract_experience_years(self, text: str) -> float:
        """Estimates total years of professional/internship experience."""
        # Check explicit mentions: "X years of experience"
        explicit = re.search(r"(\d+(?:\.\d+)?)\+?\s*(?:years?|yrs?)\s+(?:of\s+)?(?:experience|exp)", text, re.IGNORECASE)
        if explicit:
            try:
                return float(explicit.group(1))
            except ValueError:
                pass

        # Check year spans (e.g. 2021 - 2024)
        current_year = datetime.now().year
        year_ranges = re.findall(r"\b(20[1-2][0-9])\s*[-–—to]+\s*(20[1-2][0-9]|present|current)\b", text, re.IGNORECASE)
        total_years = 0.0
        for start_str, end_str in year_ranges:
            try:
                start = int(start_str)
                end = current_year if end_str.lower() in ["present", "current"] else int(end_str)
                if end >= start and (end - start) <= 15:
                    total_years += (end - start)
            except ValueError:
                continue

        # Fresher/Student detection: cap or default
        if total_years > 20:
            total_years = 2.0
        return round(total_years, 1)

    def extract_skills(self, text: str) -> Dict[str, List[str]]:
        """Extracts technical skills categorized by domain."""
        lower_text = text.lower()
        categorized_skills: Dict[str, List[str]] = {}
        all_unique: set = set()

        for category, skill_list in self.SKILL_TAXONOMY.items():
            matched = []
            for skill in skill_list:
                # Use word boundaries
                pattern = rf"(?:\b|\W){re.escape(skill)}(?:\b|\W)"
                if re.search(pattern, lower_text):
                    # Format nicely
                    nice_name = skill.upper() if len(skill) <= 4 and skill not in ["c", "go", "r"] else skill.title()
                    matched.append(nice_name)
                    all_unique.add(nice_name)
            if matched:
                categorized_skills[category] = sorted(list(set(matched)))

        categorized_skills["all_skills"] = sorted(list(all_unique))
        return categorized_skills

    def compute_domain_alignment(self, candidate_skills: List[str]) -> List[Dict[str, Any]]:
        """
        Agent Decision: Computes alignment between candidate's extracted skills
        and SmartInterview's internal knowledge base domains.
        """
        active_subjects = []
        if self.db:
            active_subjects = self.db.query(Subject).filter(Subject.is_active == True).all()

        # Fallback to standard core domains if DB has no subjects yet
        subject_data = []
        if active_subjects:
            for s in active_subjects:
                subject_data.append({"name": s.name, "code": s.code.lower()})
        else:
            subject_data = [
                {"name": "CN", "code": "cn"},
                {"name": "DAA", "code": "daa"},
                {"name": "SE", "code": "se"},
                {"name": "WT", "code": "wt"},
            ]

        candidate_skills_lower = [s.lower() for s in candidate_skills]
        domain_alignments = []

        for sub in subject_data:
            code = sub["code"]
            name = sub["name"]
            keywords = self.SUBJECT_KEYWORD_MAP.get(code, [name.lower()])

            # Count matching skills
            matched_terms = []
            for skill in candidate_skills_lower:
                for kw in keywords:
                    if kw in skill or skill in kw:
                        matched_terms.append(skill)
                        break

            matched_unique = sorted(list(set(matched_terms)))
            match_score = min(1.0, round(len(matched_unique) / 3.0, 2)) if matched_unique else 0.1

            # Decision tier
            if match_score >= 0.7:
                fit_level = "High Alignment"
            elif match_score >= 0.3:
                fit_level = "Moderate Alignment"
            else:
                fit_level = "Foundational / Exploration Required"

            domain_alignments.append({
                "subject_name": name,
                "subject_code": code,
                "match_score": match_score,
                "fit_level": fit_level,
                "overlapping_skills": matched_unique,
            })

        # Sort by match score descending
        domain_alignments.sort(key=lambda x: x["match_score"], reverse=True)
        return domain_alignments

    def compute_completeness(self, profile: Dict[str, Any]) -> Tuple[int, List[str]]:
        """
        Agent Decision: Computes profile completeness score (0-100%) and warnings.
        """
        score = 0
        suggestions = []

        if profile.get("full_name") and profile["full_name"] != "Candidate":
            score += 15
        else:
            suggestions.append("Candidate name could not be definitively verified from the resume header.")

        if profile.get("email"):
            score += 20
        else:
            suggestions.append("No email address found in the uploaded resume.")

        if profile.get("phone"):
            score += 15
        else:
            suggestions.append("Phone number not detected.")

        if profile.get("education") and profile["education"] != "Technical Degree":
            score += 20
        else:
            suggestions.append("Formal degree or GPA not clearly specified.")

        skills_count = len(profile.get("skills", []))
        if skills_count >= 5:
            score += 20
        elif skills_count > 0:
            score += 10
            suggestions.append("Fewer than 5 technical skills detected; consider adding more core competencies.")
        else:
            suggestions.append("No technical skills were detected from the resume.")

        if profile.get("experience_years", 0.0) >= 0.0:
            score += 10

        return min(score, 100), suggestions

    def extract_summary(self, text: str, name: str, education: str, experience_years: float, skills: List[str]) -> str:
        """Extracts executive summary/objective or constructs a comprehensive candidate summary."""
        # Look for explicit Summary/Objective section
        match = re.search(r"(?:summary|professional summary|executive summary|career objective|objective)[:\s\n]+([\s\S]{30,400}?)(?:\n\s*\n|[A-Z][A-Za-z\s]{3,20}:|\bexperience\b|\beducation\b|\bskills\b|\bprojects\b)", text, re.IGNORECASE)
        if match:
            clean = " ".join(match.group(1).split())
            if len(clean) > 30:
                return clean

        # Synthesis fallback
        exp_desc = f"{experience_years} years of professional and technical experience" if experience_years > 0 else "foundational technical background"
        skills_sample = ", ".join(skills[:5]) if skills else "Computer Science, Algorithms & Software Engineering"
        return f"Candidate with {exp_desc} in {skills_sample}. Possesses education in {education} with strong adaptive problem-solving competencies."

    def extract_projects(self, text: str) -> List[Dict[str, str]]:
        """Extracts candidate projects with title and description."""
        projects = []
        proj_match = re.search(r"(?:academic projects|personal projects|key projects|projects)[:\s\n]+([\s\S]{30,1200}?)(?:\n\s*\n\s*[A-Z]|\beducation\b|\bexperience\b|\bcertifications\b|\bskills\b|$)", text, re.IGNORECASE)
        if proj_match:
            section = proj_match.group(1)
            lines = [l.strip() for l in section.split("\n") if l.strip()]
            current_title = ""
            current_desc = []
            for line in lines:
                if ":" in line:
                    possible_title, description = line.split(":", 1)
                    possible_title = possible_title.strip()
                    if 3 <= len(possible_title) <= 60 and description.strip():
                        if current_title:
                            projects.append({"title": current_title, "description": " ".join(current_desc)})
                        current_title = possible_title
                        current_desc = [description.strip()]
                        continue
                if line.startswith(("-", "•", "*", "–")) or len(line) > 80:
                    if current_title:
                        current_desc.append(line.lstrip("-•*– ").strip())
                    else:
                        current_title = line.lstrip("-•*– ").strip()
                elif len(line) < 60 and not line.endswith("."):
                    if current_title:
                        projects.append({"title": current_title, "description": " ".join(current_desc)})
                        current_desc = []
                    current_title = line
                else:
                    if current_title:
                        current_desc.append(line)
            if current_title:
                projects.append({"title": current_title, "description": " ".join(current_desc)})

        if not projects:
            p_matches = re.findall(r"(?:Project|System|Application|Engine|Portal|App|Platform)[:\s]+([^\n]{5,60})", text, re.IGNORECASE)
            for pm in p_matches[:4]:
                projects.append({"title": pm.strip(), "description": "Technical project implemented by candidate."})

        return projects[:5]

    def extract_certifications(self, text: str) -> List[str]:
        """Extracts technical certifications and credentials."""
        certs = []
        cert_keywords = [
            "AWS Certified Solutions Architect", "AWS Certified Developer", "AWS Certified Cloud Practitioner",
            "AWS Certified", "Microsoft Certified: Azure", "Azure Fundamentals", "Azure Developer",
            "Google Cloud Certified", "GCP Associate Cloud Engineer", "GCP Professional",
            "Oracle Certified Professional", "Oracle Certified Associate", "Java SE Certified",
            "Cisco Certified Network Associate", "CCNA", "CCNP",
            "Certified Kubernetes Administrator", "CKA", "CKAD",
            "CompTIA Security+", "CompTIA Network+", "CompTIA A+",
            "Meta Certified Front-End Developer", "Meta Certified Back-End Developer",
            "Coursera Verified Certificate", "HackerRank Problem Solving", "HackerRank Certified"
        ]
        lower_text = text.lower()
        for ck in cert_keywords:
            if ck.lower() in lower_text:
                certs.append(ck)

        generic = re.findall(r"(?:certified in|certification in|certificate in)\s+([A-Za-z0-9\s\+\#]{3,30})", text, re.IGNORECASE)
        for g in generic:
            title = g.strip().title()
            if title not in certs and len(title) > 3:
                certs.append(f"Certified in {title}")

        return sorted(list(set(certs)))

    def analyze_resume(self, resume_text: str) -> Dict[str, Any]:
        """
        Executes full Profile Agent analysis pipeline and makes structural decisions.
        """
        name = self.extract_name(resume_text)
        email = self.extract_email(resume_text)
        phone = self.extract_phone(resume_text)
        education = self.extract_education(resume_text)
        experience_years = self.extract_experience_years(resume_text)
        skills_dict = self.extract_skills(resume_text)
        all_skills = skills_dict.get("all_skills", [])
        summary = self.extract_summary(resume_text, name, education, experience_years, all_skills)
        projects = self.extract_projects(resume_text)
        certifications = self.extract_certifications(resume_text)

        # Dynamic domain alignment decision
        domain_alignments = self.compute_domain_alignment(all_skills)

        # Completeness decision
        profile_dict = {
            "full_name": name,
            "email": email,
            "phone": phone,
            "summary": summary,
            "education": education,
            "experience_years": experience_years,
            "skills": all_skills,
            "projects": projects,
            "certifications": certifications,
            "resume_status": "uploaded",
        }
        completeness_score, suggestions = self.compute_completeness(profile_dict)

        # Formulate Interview Planning Directives for the next agent
        top_domain = domain_alignments[0]["subject_name"] if domain_alignments else "General CS"
        initial_difficulty = "beginner" if experience_years < 1.0 else ("intermediate" if experience_years < 3.0 else "advanced")

        planning_directives = {
            "primary_subject": top_domain,
            "suggested_initial_difficulty": initial_difficulty,
            "domain_priorities": [d["subject_name"] for d in domain_alignments],
            "total_detected_skills": len(all_skills),
        }

        return {
            "profile": profile_dict,
            "categorized_skills": skills_dict,
            "domain_alignments": domain_alignments,
            "completeness_score": completeness_score,
            "suggestions": suggestions,
            "planning_directives": planning_directives,
            "raw_text_length": len(resume_text),
        }
