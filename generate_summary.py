import pandas as pd
import os

def generate_lecture_summary(input_file='final_schedule_robust.xlsx', sheet_name='Simplified Schedule', output_file='lecture_summary.xlsx'):
    print(f"--- Generating Lecture Summary ---")

    if not os.path.exists(input_file):
        print(f"Error: {input_file} not found. Please run the scheduler first.")
        return

    # Load the Simplified Schedule tab, treating the first column (Trainer Names) as the index
    try:
        df = pd.read_excel(input_file, sheet_name=sheet_name, index_col=0)
    except ValueError:
        print(f"Error: Could not find sheet '{sheet_name}' in {input_file}.")
        return

    # Prepare lists to hold our new column data
    topics = []
    reviewers = []
    assignees = []
    lecturers_list = []
    backups_list = []

    # Iterate through each column (which represents a Topic/Lecture)
    for column in df.columns:
        # Skip the metadata column if it exists
        if column == "Source Class":
            continue
            
        topics.append(column)
        
        current_reviewer = ""
        current_assignee = ""
        current_lecturers = []
        current_backups = []

        # Iterate through every trainer for this specific topic
        for trainer_name, cell_value in df[column].items():
            val_str = str(cell_value).strip()
            
            # Skip empty cells
            if pd.isna(cell_value) or val_str == "" or val_str.lower() == "nan":
                continue
            
            # 1. Identify Main Reviewer
            if "♦" in val_str:
                current_reviewer = trainer_name
                
            # 2. Identify Main Assignee
            if "★" in val_str:
                current_assignee = trainer_name
                
            # 3. Identify Backups
            if "backup" in val_str.lower():
                current_backups.append(trainer_name)
                
            # 4. Identify General Lecturers (Anyone assigned to a 'Group', including Assignees/Reviewers)
            elif "group" in val_str.lower():
                current_lecturers.append(trainer_name)

        # Store the collected names for this topic
        reviewers.append(current_reviewer)
        assignees.append(current_assignee)
        
        # Join multiple names with commas for cleaner reading
        lecturers_list.append(", ".join(current_lecturers))
        backups_list.append(", ".join(current_backups))

    # Create the new summary DataFrame
    summary_df = pd.DataFrame({
        "Lecture": topics,
        "Main Reviewer": reviewers,
        "Main Assignee": assignees,
        "Lecturers": lecturers_list,
        "Backup": backups_list
    })

    # Save to a new Excel file
    summary_df.to_excel(output_file, index=False)
    print(f"Successfully saved summary to {output_file}")

if __name__ == "__main__":
    # Make sure to run this in the same folder as your generated schedule
    generate_lecture_summary()
