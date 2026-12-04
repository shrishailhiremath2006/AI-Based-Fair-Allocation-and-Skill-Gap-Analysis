
# AI-Based Fair Allocation and Skill Gap Analysis

<p align="center">
  <b>An Intelligent Internship Allocation Platform Using Skill Matching and the Gale-Shapley Algorithm</b>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.11-blue?style=for-the-badge&logo=python" />
  <img src="https://img.shields.io/badge/AI-Machine%20Learning-green?style=for-the-badge" />
  <img src="https://img.shields.io/badge/Algorithm-Gale--Shapley-orange?style=for-the-badge" />
  <img src="https://img.shields.io/badge/Status-Development-yellow?style=for-the-badge" />
</p>

---

## 📌 Project Overview

The **AI-Based Fair Allocation and Skill Gap Analysis** system is an intelligent platform designed to simplify and improve the internship allocation process.

The system analyzes student profiles, resumes, technical skills, and internship requirements to recommend suitable internship opportunities.

It uses skill-matching techniques and the **Gale-Shapley Stable Matching Algorithm** to support fair and preference-based allocation between students and internship opportunities.

The platform also identifies missing skills and provides insights to help students improve their employability.

## 🎯 Problem Statement

Traditional internship allocation processes often involve manual screening, subjective decisions, and inefficient matching between student capabilities and internship requirements.

This project aims to develop an intelligent and fair allocation system that matches students with suitable internships based on their skills, preferences, and eligibility while identifying skill gaps.

## 🎯 Objectives

- Automate the internship allocation process.
- Analyze student skills using resume information.
- Match students with suitable internship opportunities.
- Apply the Gale-Shapley algorithm for stable allocation.
- Identify missing skills and skill gaps.
- Improve transparency and fairness in internship selection.

## ✨ Key Features

- **Student Registration:** Students can create accounts and manage their profiles.
- **Resume Upload:** Upload resumes to extract relevant skills.
- **Skill Analysis:** Analyze technical and professional skills.
- **Internship Recommendation:** Recommend internships based on student skills.
- **Fair Allocation:** Use the Gale-Shapley algorithm for stable matching.
- **Skill Gap Detection:** Identify missing skills required for internships.
- **Admin Dashboard:** Allow administrators to manage students and internships.
- **Allocation Results:** Display internship allocation results.

## 🧠 Algorithm Used

### Gale-Shapley Stable Matching Algorithm

The Gale-Shapley algorithm is a stable matching algorithm used to match two groups based on their preferences.

In this project:

1. Students are matched with internship opportunities.
2. Students and internships have preference lists.
3. The algorithm evaluates preferences and proposes matches.
4. Unmatched students continue proposing to suitable internships.
5. The process continues until stable matching is achieved or no further valid matches are possible.

**Advantages:**
- Reduces preference conflicts.
- Produces stable matching under the defined preference lists.
- Supports systematic internship allocation.
- Improves transparency in allocation.

## 📊 Skill Gap Analysis

The skill gap analysis module compares:

- Skills currently possessed by students.
- Skills required by internship opportunities.

It identifies:

- Matched skills.
- Missing skills.
- Skill improvement areas.
- Recommended learning priorities.

## 🛠️ Technology Stack

### Frontend
- HTML
- CSS
- JavaScript
- React (if implemented)

### Backend
- Python
- Flask / FastAPI (as implemented)

### Database
- MongoDB / MySQL / SQLite (as implemented)

### Algorithms and Techniques
- Gale-Shapley Stable Matching Algorithm
- Resume Skill Extraction
- Skill Matching
- Skill Gap Analysis

## ⚙️ System Workflow

1. Student registers and logs in.
2. Student completes their profile.
3. Student uploads their resume.
4. The system extracts student skills.
5. Admin adds internship opportunities and requirements.
6. The system compares student skills with internship requirements.
7. Skill gaps are identified.
8. Preference lists are generated.
9. Gale-Shapley algorithm performs stable allocation.
10. Students view their allocation results.

## 🚀 Getting Started

### Prerequisites

- Python 3.x
- Node.js (if using React)
- Git
- Required database

### 1. Clone the Repository

```bash
git clone https://github.com/shrishailhiremath2006/AI-Based-Fair-Allocation-and-Skill-Gap-Analysis.git
```

### 2. Navigate to the Project

```bash
cd AI-Based-Fair-Allocation-and-Skill-Gap-Analysis
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

### 4. Run the Application

Use the appropriate command for your backend:

```bash
python app.py
```

If your application uses a different entry-point file, replace `app.py` with its actual filename.

## 📁 Project Structure

```text
AI-Based-Fair-Allocation-and-Skill-Gap-Analysis/
│
├── frontend/
│   ├── src/
│   ├── public/
│   └── package.json
│
├── backend/
│   ├── app.py
│   ├── requirements.txt
│   └── modules/
│
├── uploads/
├── screenshots/
├── README.md
└── .gitignore
```

*Update this structure according to your actual project folders and files.*

## 🔮 Future Enhancements

- Advanced machine learning-based skill extraction.
- Personalized learning recommendations.
- Integration with real internship platforms.
- Advanced analytics for administrators.
- Automated resume evaluation.
- Improved allocation based on multiple eligibility criteria.

## 👨‍💻 Author

**Shrishail Hiremath**

B.E. Computer Science and Engineering (AIML)  
New Horizon College of Engineering, Bengaluru

- GitHub: https://github.com/shrishailhiremath2006
- Project Repository: https://github.com/shrishailhiremath2006/AI-Based-Fair-Allocation-and-Skill-Gap-Analysis

---

<p align="center">
  <b>AI-Based Fair Allocation and Skill Gap Analysis</b>
  <br>
  Making Internship Allocation Smarter, Fairer and More Transparent.
</p>
