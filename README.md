# Task & Resource Scheduler

A constraint programming script built with Python and Google OR-Tools (CP-SAT). It assigns personnel (e.g., lecturers, staff, or volunteers) to tasks or time slots based on preferences, workload limits, location capacities, and defined specialized roles.

## What This Project Does

This project automates seasonal scheduling for large teams. Balancing dozens of individuals, multiple physical locations, safety rules, and individual preferences manually is error-prone and time-consuming.

By defining scheduling rules as mathematical constraints, this tool eliminates conflicts, guarantees equitable distribution of workload and travel, and maximizes overall team satisfaction based on ranked preferences.

## Features

- **Preference Matching:** Assigns tasks based on individual preference scores.
- **Workload Limits:** Restricts assignments to a balanced range (e.g., 10–12 main tasks per person).
- **Pacing Constraints:** Limits assignments to a maximum of 2 consecutive tasks per person.
- **Capacity & Safety Limits:** Ensures at least one person from every home group/location is unassigned during each time slot as a safety net.
- **Role Distribution:**
  - Distributes specialized roles (Main Assignee, Main Reviewer) with max difference of 1 between candidates.
  - Distributes backup duties evenly across the roster (2 or 3 per person).
- **Location Routing:** Routes personnel from larger groups to cover location deficits of smaller groups, minimizing overall travel.

## Prerequisites

Python 3.x is required, along with the following libraries:

```
pip install pandas numpy ortools xlsxwriter openpyxl
```

## Expected Input Data

The script requires an Excel file named `preferences.xlsx` in the execution directory. If missing, the script generates a sample dataset.

**Input Structure:**

|       |       | Task 1 | Task 2 | Task 3 | ... |
|-------|-------|--------|--------|--------|-----|
| Name  | Source Group | Score | Score | Score | ... |

- **Column A (Name):** Full names of the individuals.
- **Column B (Source Group):** Home group, location, or department.
- **Columns C onwards (Preferences):** Numerical score indicating preference (higher is better, e.g., 0.1 to 1.0).

## Logic and Implementation

- **Variables:** Boolean variables for home and away assignments.
- **Hard Constraints:** Enforced by CP-SAT solver (backup limits, consecutive assignments, etc.).
- **Objective Function:** Maximizes total preference score, weighting main assignments higher than backups.

## Outputs

`final_schedule_robust.xlsx` with two tabs:

- **Detailed Schedule:** Assignments, roles, preference rank, Avg Rank, Total Away Assignments, Total Backups.
- **Simplified Schedule:** Formatted grid for distribution (★ and ♦ denote special roles).

## Usage

1. Clone the repository.
2. Place `preferences.xlsx` in the directory.
3. Execute the scheduler:

```
python main_scheduler.py
```

(Optional) Generate a pivot table of the simplified schedule:

```
python generate_summary.py
```

## Customization

- **Workload Limits:** Modify `model.Add(workload >= 10)` and `model.Add(workload <= 12)` in the script.
- **Eligible Roles:** Update `assignee_targets` and `reviewer_targets` lists with target names.

## Getting Started with Similar Projects

Google OR-Tools is recommended for CP-SAT schedulers:

1. **Initialize Model:**
```python
model = cp_model.CpModel()
```

2. **Define Variables:**
```python
shift_A = model.NewBoolVar('shift_A')
```

3. **Define Constraints:**
```python
model.Add(sum(shifts) == exactly_needed)
model.Add(sum(person_shifts) <= max_shifts_per_week)
```

4. **Set Objective:**
```python
model.Maximize(total_preference_score)
```

5. **Solve:**
```python
solver = cp_model.CpSolver()
status = solver.Solve(model)
```

6. Parse results into a readable format (e.g., Pandas DataFrame).

Refer to [Google OR-Tools CP-SAT Documentation](https://developers.google.com/optimization) for advanced techniques like shift requests, routing, and bin packing.

