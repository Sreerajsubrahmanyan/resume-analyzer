# Resume Analyzer — Copilot Instructions

## Project

This is a Django-based AI Resume Analyzer.

The goal is to build a polished, portfolio-quality application that analyzes a resume against a job description.

The application should eventually support:

- Resume PDF upload
- PDF text extraction
- Job description input
- Resume/JD similarity analysis
- Skill extraction
- Matching skills
- Missing skills
- Experience analysis
- Resume scoring
- Actionable improvement recommendations
- Analysis history
- Responsive UI

## Development Rules

Before making changes:

1. Inspect the existing project structure.
2. Understand the existing Django configuration.
3. Do not recreate the Django project.
4. Do not overwrite working configuration unnecessarily.
5. Do not modify unrelated files.
6. Prefer small, logically grouped changes.

Always keep the project runnable.

After significant changes, check for errors and run appropriate tests.

## Django Architecture

Use Django conventions.

Keep responsibilities separated:

- models → database structure
- views → request/response handling
- forms → validation
- services → business logic
- analyzer modules → AI/ML logic
- templates → presentation
- static files → frontend assets

Do not put the entire application logic inside views.py.

Avoid giant functions.

Avoid unnecessary abstraction and over-engineering.

## AI/ML

The core application should work without requiring a paid AI API.

Prefer local/free technologies such as:

- pypdf
- scikit-learn
- spaCy
- Python standard library

Keep analysis logic modular.

A reasonable architecture is:

analyzer/
    extractor.py
    text_processor.py
    skill_extractor.py
    matcher.py
    scorer.py
    recommender.py

Do not mix AI/ML implementation directly into Django templates.

## UI/UX — VERY IMPORTANT

The UI must NOT look like a generic Django tutorial project.

Avoid:

- default Bootstrap appearance
- generic admin dashboards
- excessive cards
- huge gradients
- generic blue buttons
- basic centered forms
- unnecessary sidebars
- repetitive rounded rectangles
- template-like AI interfaces

Create an original, modern SaaS-style interface.

The visual quality is a major project requirement.

Prioritize:

- excellent typography
- strong visual hierarchy
- generous whitespace
- subtle borders
- restrained shadows
- elegant hover states
- smooth transitions
- polished loading states
- polished empty states
- polished error states
- responsive design
- accessible contrast
- clear information hierarchy

Use one restrained accent color rather than many competing colors.

Do not copy the visual design of another product.

## Resume Upload UX

The upload experience should feel polished.

Support:

- drag and drop
- PDF validation
- filename display
- file size display
- remove/replace interaction
- loading state
- useful validation errors

## Analysis Results UX

Do not simply display:

"Score: 82%"

Instead, create a visually strong score visualization.

The results page should clearly communicate:

- overall match score
- matching skills
- missing skills
- partial matches
- experience match
- keyword match
- strengths
- weaknesses
- recommendations

Use appropriate visualizations, typography, progress indicators, tables, badges, and sections.

Do not turn every piece of information into a card.

## Responsive Design

The application must work properly on:

- desktop
- laptop
- tablet
- mobile

Do not simply shrink the desktop interface.

## Security

Treat uploaded files as untrusted.

Implement appropriate:

- file type validation
- file size validation
- safe file handling
- CSRF protection
- form validation
- input validation

Never execute uploaded files.

## Dependencies

Do not install packages unless they are actually needed.

Prefer lightweight, well-maintained dependencies.

Before adding a dependency, explain why it is needed.

## Git

Keep changes easy to review.

Do not make unrelated changes.

Do not modify `.gitignore` unless necessary.

Do not commit:

- venv/
- secrets
- `.env`
- local databases
- generated files
- logs

Use clear commit messages.

## Coding Style

Write clean, readable Python.

Use meaningful names.

Avoid duplicated code.

Keep functions reasonably small.

Use comments only when they provide useful context.

Prefer straightforward solutions over clever ones.

## Important Workflow

Do not implement the entire application in one huge change.

Build incrementally:

1. Project/app structure
2. Base UI/design system
3. Resume upload
4. PDF extraction
5. Job description input
6. Analysis engine
7. Results page
8. API
9. Loading/error states
10. Responsive polish
11. Tests
12. Documentation

After each major step:

- verify the application still runs
- inspect changed files
- fix errors before continuing

When asked to implement something, first briefly explain the approach, then make the changes.

At the end of a task, summarize:

- files created
- files modified
- dependencies added
- commands to run
- tests performed
- any remaining issues