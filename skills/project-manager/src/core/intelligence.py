import json
import logging
import os

class IntelligenceEngine:
    """
    AI Engine supporting both Heuristics (Rule-based) and LLM (API-based).
    Configurable via data/config.json.
    """
    def __init__(self, logger=None, config_path="skills/project-manager/data/config.json"):
        self.logger = logger or logging.getLogger(__name__)
        self.config = self._load_config(config_path)
        
        # Domain Knowledge Base (Heuristic Fallback)
        self.domains = {
            "api": ["REST", "GraphQL", "Swagger", "Postman", "Endpoint", "Backend", "API"],
            "ui": ["React", "Vue", "Angular", "CSS", "Frontend", "Mobile", "App", "UI", "UX"],
            "db": ["SQL", "NoSQL", "Schema", "Migration", "Redis", "Data", "Database"],
            "security": ["Auth", "OAuth", "JWT", "Encryption", "Audit", "PenTest", "Secure", "Login"],
            "ops": ["Docker", "K8s", "CI/CD", "Deploy", "Monitor", "Log", "Pipeline"]
        }
        
        # Task Templates (Heuristic Fallback)
        self.templates = {
            "api": [
                {"title": "Design API Specification (OpenAPI)", "labels": ["type:design", "domain:api"]},
                {"title": "Implement Core Endpoints", "labels": ["type:dev", "domain:api"]},
                {"title": "Write Integration Tests for API", "labels": ["type:test", "domain:api"]}
            ],
            "ui": [
                {"title": "Design UI Mockups / Wireframes", "labels": ["type:design", "domain:ui"]},
                {"title": "Implement Frontend Components", "labels": ["type:dev", "domain:ui"]},
                {"title": "Conduct UX Review", "labels": ["type:test", "domain:ui"]}
            ],
            "db": [
                {"title": "Design Database Schema", "labels": ["type:design", "domain:db"]},
                {"title": "Implement Data Migration Scripts", "labels": ["type:dev", "domain:db"]}
            ],
            "security": [
                {"title": "Design Authentication Flow (OAuth/JWT)", "labels": ["type:design", "domain:security"]},
                {"title": "Conduct Security Audit", "labels": ["type:test", "domain:security"]}
            ],
            "ops": [
                {"title": "Setup CI/CD Pipeline", "labels": ["type:ops", "domain:ops"]},
                {"title": "Configure Monitoring & Alerts", "labels": ["type:ops", "domain:ops"]}
            ]
        }

    def _load_config(self, path):
        if os.path.exists(path):
            try:
                with open(path, 'r') as f:
                    return json.load(f)
            except:
                return {}
        return {}

    def analyze_requirement(self, text):
        """
        Entry point for analysis.
        Checks config to decide between LLM and Heuristics.
        """
        mode = self.config.get("intelligence", {}).get("mode", "heuristic")
        
        if mode == "llm":
            self.logger.info("Attempting AI Analysis via LLM...")
            tasks = self._call_llm(text)
            if tasks:
                return tasks
            self.logger.warning("LLM failed or returned empty. Falling back to Heuristics.")
        
        return self._analyze_heuristic(text)

    def _call_llm(self, text):
        """
        Calls OpenClaw native agent capability to generate tasks.
        Bypasses direct API calls to reuse the configured agent's intelligence.
        """
        prompt = f"""
        You are a Senior Project Manager and Technical Architect.
        Analyze the following requirement deeply. Break it down into concrete, actionable technical tasks (5-10 tasks).
        
        Requirement: "{text}"
        
        Output format: JSON Array of objects.
        
        Each object MUST have:
        - "title": Concise, action-oriented title (e.g., "Design User Schema").
        - "body": Detailed description including:
            - **Goal**: What needs to be achieved.
            - **Technical Considerations**: API endpoints, DB changes, libraries.
            - **Acceptance Criteria**: Bullet points for DoD (Definition of Done).
        - "labels": Array of strings.
            - Must include ONE phase label: 'type:design', 'type:dev', or 'type:test'.
            - Must include domain labels: 'domain:api', 'domain:ui', 'domain:db', 'domain:security'.
            - Optional priority: 'p1', 'p2'.
        - "estimation": Story points (Fibonacci: 1, 2, 3, 5, 8).
        
        Example JSON Output:
        [
          {{
            "title": "Design Database Schema for User Profile",
            "body": "**Goal**: Create scalable schema for user profiles.\\n**Tech**: PostgreSQL, JSONB for preferences.\\n**DoD**:\\n- [ ] Schema migration script created\\n- [ ] Indexes added for email lookup",
            "labels": ["type:design", "domain:db", "p1"],
            "estimation": 3
          }}
        ]
        """
        
        import subprocess
        try:
            # Using 'openclaw agent' to leverage native LLM capabilities without local config
            # Defaulting to 'analyst-agent' as the specialized role for requirements
            cmd = [
                "openclaw", "agent", 
                "--agent", "analyst-agent", 
                "--message", prompt, 
                "--json"
            ]
            self.logger.info(f"Invoking OpenClaw native agent: {' '.join(cmd[:4])}...")
            
            result = subprocess.run(cmd, capture_output=True, text=True, check=True)
            data = json.loads(result.stdout)
            
            # Extract content from the first payload
            content = data.get("result", {}).get("payloads", [{}])[0].get("text", "")
            
            if not content:
                self.logger.error("OpenClaw agent returned an empty response.")
                return None
                
            # Clean up potential markdown blocks
            if "```json" in content:
                content = content.split("```json")[1].split("```")[0].strip()
            elif "```" in content:
                content = content.split("```")[1].split("```")[0].strip()
            
            return json.loads(content)
                
        except subprocess.CalledProcessError as e:
            self.logger.error(f"OpenClaw CLI call failed: {e.stderr}")
            return None
        except (json.JSONDecodeError, KeyError, IndexError) as e:
            self.logger.error(f"Failed to parse OpenClaw agent response: {e}")
            return None
        except Exception as e:
            self.logger.error(f"Unexpected error calling OpenClaw native capability: {e}")
            return None

    def _analyze_heuristic(self, text):
        """
        Legacy heuristic analysis.
        """
        detected_domains = set()
        text_lower = text.lower()
        
        # 1. Detect Domains
        for domain, keywords in self.domains.items():
            for kw in keywords:
                if kw.lower() in text_lower:
                    detected_domains.add(domain)
                    break
        
        # Heuristic improvements
        if "api" in text_lower or "backend" in text_lower: detected_domains.add("api")
        
        # Always suggest Ops/Security for robust projects
        if not detected_domains:
            detected_domains.add("api") # Default
        
        detected_domains.add("ops")
        detected_domains.add("security")
        
        self.logger.info(f"Heuristic Analysis: Detected domains: {list(detected_domains)}")
        
        # 2. Generate Tasks
        suggested_tasks = []
        for domain in detected_domains:
            templates = self.templates.get(domain, [])
            for tmpl in templates:
                # Contextualize title
                context_title = tmpl['title']
                if domain == 'api' and 'user' in text_lower:
                    context_title += " for User Module"
                
                suggested_tasks.append({
                    "title": context_title,
                    "labels": tmpl['labels']
                })
                
        return suggested_tasks

    def generate_design_checklist(self, requirement_title, requirement_body):

        """
        Generates a design checklist based on requirement context.
        """
        checklist = []
        text = (requirement_title + " " + requirement_body).lower()
        
        if "api" in text or "backend" in text:
            checklist.extend([
                "- [ ] Define API Endpoints (Method, URL, Params)",
                "- [ ] Design Data Models (Schema)",
                "- [ ] Handle Error Codes & Responses"
            ])
        if "ui" in text or "frontend" in text:
            checklist.extend([
                "- [ ] Create Wireframes / Mockups",
                "- [ ] Define Component Hierarchy",
                "- [ ] Check Responsiveness (Mobile/Desktop)"
            ])
        if "security" in text or "auth" in text:
            checklist.extend([
                "- [ ] Review Authentication Flow",
                "- [ ] Check Data Encryption Requirements"
            ])
            
        if not checklist:
            checklist.append("- [ ] General Design Review")
            
        return "\n".join(checklist)
