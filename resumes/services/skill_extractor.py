import re


SKILL_ALIASES = {
    "Python": ("python",),
    "JavaScript": ("javascript", "js"),
    "TypeScript": ("typescript", "ts"),
    "Java": ("java",),
    "C++": ("c++",),
    "C#": ("c#", "c sharp"),
    "Ruby": ("ruby",),
    "PHP": ("php",),
    "Swift": ("swift",),
    "Kotlin": ("kotlin",),
    "Rust": ("rust",),
    "SQL": ("sql", "structured query language"),
    "HTML": ("html",),
    "CSS": ("css",),
    "React": ("react", "react.js"),
    "Angular": ("angular",),
    "Vue.js": ("vue", "vue.js"),
    "Node.js": ("node.js", "nodejs"),
    "Django": ("django",),
    "Flask": ("flask",),
    "FastAPI": ("fastapi", "fast api"),
    "Spring Boot": ("spring boot",),
    ".NET": (".net", "dotnet"),
    "ASP.NET": ("asp.net",),
    "REST APIs": ("rest api", "restful api"),
    "GraphQL": ("graphql",),
    "Docker": ("docker",),
    "Kubernetes": ("kubernetes", "k8s"),
    "AWS": ("aws", "amazon web services"),
    "Microsoft Azure": ("azure",),
    "Google Cloud": ("google cloud", "gcp"),
    "Git": ("git",),
    "CI/CD": ("ci/cd", "continuous integration", "continuous delivery"),
    "Linux": ("linux",),
    "Terraform": ("terraform",),
    "Jenkins": ("jenkins",),
    "PostgreSQL": ("postgresql", "postgres"),
    "MySQL": ("mysql",),
    "MongoDB": ("mongodb", "mongo db"),
    "Redis": ("redis",),
    "Pandas": ("pandas",),
    "NumPy": ("numpy",),
    "scikit-learn": ("scikit-learn", "sklearn"),
    "TensorFlow": ("tensorflow",),
    "PyTorch": ("pytorch",),
    "Machine Learning": ("machine learning",),
    "Data Analysis": ("data analysis",),
    "Data Visualization": ("data visualization",),
    "Microsoft Excel": ("microsoft excel", "excel"),
    "Tableau": ("tableau",),
    "Power BI": ("power bi",),
    "Figma": ("figma",),
    "Agile": ("agile",),
    "Scrum": ("scrum",),
    "Project Management": ("project management",),
    "Communication": ("communication",),
    "Leadership": ("leadership",),
    "Problem Solving": ("problem solving", "problem-solving"),
}

_COMPILED_ALIASES = tuple(
    (
        skill,
        tuple(
            re.compile(rf"(?<!\w){re.escape(alias)}(?!\w)", re.IGNORECASE)
            for alias in aliases
        ),
    )
    for skill, aliases in SKILL_ALIASES.items()
)


def extract_skills(text):
    if not text:
        return []

    normalized_text = text.casefold()
    detected_skills = []
    for skill, patterns in _COMPILED_ALIASES:
        if any(pattern.search(normalized_text) for pattern in patterns):
            detected_skills.append(skill)

    return detected_skills
