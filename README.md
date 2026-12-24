# Electricity Consumption Forecasting in Germany

## Project Overview 

This project is developed as part of the Advanced Analytics course in the winter semester 2026/27.

The objective is to analyze historical electricity consumption in Germany and develop forecasting models to predict future electricity demand. Different forecasting approaches will be evaluated and compared to identify their strengths and limitations.

## Dataset

- **Source:** SMARD Electricity Market Data
- **Country:** Germany
- **Variable:** Actual electricity consumption
- **Period:** January 2021 – November 2026
- **Original resolution:** 15 minutes
- **Format:** CSV
- **Website:** https://www.smard.de/

## Project Objectives

- Analyze historical electricity consumption patterns.
- Identify trends and seasonal behavior.
- Develop baseline and advanced forecasting models.
- Compare forecasting accuracy using appropriate evaluation metrics.
- Ensure reproducibility through documented workflows and automated testing.

## Development Methodology

The project follows Spec-Driven Development (SDD) supported by AI-assisted coding.

The development workflow uses:

- Git and GitHub for version control.
- OpenCode for agentic coding.
- OpenSpec for specification management.
- pytest for automated testing.
- PyCharm as the development environment.

## Technology Stack

- Python 3.15.2
- pandas
- NumPy
- Matplotlib
- SciPy
- statsmodels
- scikit-learn
- pytest

## Environment Setup

Create a Python virtual environment:

```bash
python3 -m venv .venv
```

Activate the virtual environment on macOS or Linux:

```bash
source .venv/bin/activate
```

Install the required dependencies:

```bash
python -m pip install -r requirements.txt
```

Verify the installed dependencies:

```bash
python -m pip check
```

## Project Status

The project is currently in the initial setup and planning phase.

- [x] Git repository initialized
- [x] Python virtual environment configured
- [x] OpenSpec initialized
- [x] Python dependencies installed
- [x] Dependency and import checks completed
- [ ] Agent configuration
- [ ] Dataset integration and validation
- [ ] Project specifications
- [ ] Exploratory data analysis
- [ ] Forecasting model implementation
- [ ] Model evaluation
- [ ] Automated testing
- [ ] Final documentation

## Reproducibility

Project dependencies are recorded in `requirements.txt`. Data preprocessing decisions, model configurations, evaluation procedures, and development decisions will be documented throughout the project.
