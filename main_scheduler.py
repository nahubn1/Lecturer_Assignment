import pandas as pd
import numpy as np
import os
from ortools.sat.python import cp_model

def solve_schedule_robust(input_file='preferences.xlsx', output_file='final_schedule_robust.xlsx'):
    print(f"--- Starting Robust Fairness-Optimized Scheduling ---")

    if not os.path.exists(input_file):
        create_robust_dummy_data(input_file)

    df_raw = pd.read_excel(input_file)
    trainer_names = df_raw.iloc[:, 0].tolist()
    source_classes = df_raw.iloc[:, 1].tolist()
    df_prefs = df_raw.iloc[:, 2:].fillna(0)
    topic_names = df_prefs.columns.tolist()
    
    num_trainers = len(trainer_names)
    num_topics = len(topic_names)
    unique_classes = sorted(list(set(source_classes)))
    num_classes = len(unique_classes)
    
    assignee_targets = ["nahom", "omer", "omphile"] 
    reviewer_targets = ["aelaf", "dureti", "fenet", "kidus asebe"]
    
    assignee_indices = []
    reviewer_indices = []
    
    for idx, name in enumerate(trainer_names):
        name_lower = str(name).lower()
        if any(t in name_lower for t in assignee_targets):
            assignee_indices.append(idx)
        if any(t in name_lower for t in reviewer_targets):
            reviewer_indices.append(idx)

    class_groups = {c: [] for c in unique_classes}
    for idx, c in enumerate(source_classes):
        class_groups[c].append(idx)

    df_ranks = df_prefs.rank(axis=1, ascending=False, method='min').astype(int)

    # ==========================================
    # 2. CONFIGURE MODEL
    # ==========================================
    model = cp_model.CpModel()
    
    teach_home = {} 
    teach_away = {}
    is_teaching = {} 
    is_backup = {}
    is_main_assignee = {}
    is_main_reviewer = {}

    for i in range(num_trainers):
        for t in range(num_topics):
            teach_home[i, t] = model.NewBoolVar(f'home_{i}_{t}')
            teach_away[i, t] = model.NewBoolVar(f'away_{i}_{t}')
            is_teaching[i, t] = model.NewBoolVar(f'teach_{i}_{t}')
            is_backup[i, t] = model.NewBoolVar(f'backup_{i}_{t}')
            is_main_assignee[i, t] = model.NewBoolVar(f'main_assignee_{i}_{t}')
            is_main_reviewer[i, t] = model.NewBoolVar(f'main_reviewer_{i}_{t}')
            
            model.Add(teach_home[i, t] + teach_away[i, t] == is_teaching[i, t])
            model.Add(is_teaching[i, t] + is_backup[i, t] <= 1)
            model.Add(is_main_assignee[i, t] <= is_teaching[i, t])
            model.Add(is_main_reviewer[i, t] <= is_teaching[i, t])
            
            if i not in assignee_indices:
                model.Add(is_main_assignee[i, t] == 0)
            if i not in reviewer_indices:
                model.Add(is_main_reviewer[i, t] == 0)

    # --- CONSTRAINTS ---
    for t in range(num_topics):
        model.Add(sum(is_teaching[i, t] for i in range(num_trainers)) == num_classes)
        model.Add(sum(is_backup[i, t] for i in range(num_trainers)) == 2)
        model.Add(sum(is_main_assignee[i, t] for i in assignee_indices) == 1)
        model.Add(sum(is_main_reviewer[i, t] for i in reviewer_indices) == 1)

    for c_label, group_indices in class_groups.items():
        group_size = len(group_indices)
        safety_limit = max(1, group_size - 1) 

        for t in range(num_topics):
            if group_size >= 3:
                model.Add(sum(teach_home[i, t] for i in group_indices) == 1)
            else:
                model.Add(sum(teach_home[i, t] for i in group_indices) <= 1)
                
            model.Add(sum(is_teaching[i, t] + is_backup[i, t] for i in group_indices) <= safety_limit)
        
        if group_size == 2:
            for i in group_indices:
                for t in range(num_topics):
                    model.Add(teach_away[i, t] == 0)

    for i in range(num_trainers):
        workload = sum(is_teaching[i, t] for t in range(num_topics))
        model.Add(workload >= 10)
        model.Add(workload <= 11)

    for i in range(num_trainers):
        for t in range(num_topics - 2):
            model.Add(is_teaching[i, t] + is_teaching[i, t+1] + is_teaching[i, t+2] <= 2)

    # --- HARD FAIRNESS BOUNDS (Away & Backups) ---
    trainer_away_counts = []
    
    for i in range(num_trainers):
        a_count = model.NewIntVar(0, num_topics, f'away_count_{i}')
        b_count = model.NewIntVar(0, num_topics, f'backup_count_{i}')
        
        model.Add(a_count == sum(teach_away[i, t] for t in range(num_topics)))
        model.Add(b_count == sum(is_backup[i, t] for t in range(num_topics)))
        
        model.Add(b_count >= 2)
        model.Add(b_count <= 3)
        
        trainer_away_counts.append(a_count)

    # --- NEW: PERFECT FAIRNESS FOR ASSIGNEES & REVIEWERS ---
    if assignee_indices:
        min_assignee = num_topics // len(assignee_indices)
        max_assignee = min_assignee + 1 if num_topics % len(assignee_indices) != 0 else min_assignee
        for i in assignee_indices:
            count = sum(is_main_assignee[i, t] for t in range(num_topics))
            model.Add(count >= min_assignee)
            model.Add(count <= max_assignee)

    if reviewer_indices:
        min_reviewer = num_topics // len(reviewer_indices)
        max_reviewer = min_reviewer + 1 if num_topics % len(reviewer_indices) != 0 else min_reviewer
        for i in reviewer_indices:
            count = sum(is_main_reviewer[i, t] for t in range(num_topics))
            model.Add(count >= min_reviewer)
            model.Add(count <= max_reviewer)

    # ==========================================
    # 3. OBJECTIVE FUNCTION
    # ==========================================
    SCALING = 10000       
    BACKUP_SCALING = 100  
    objective_terms = []
    prefs = df_prefs.values.tolist()
    ranks = df_ranks.values.tolist()
    
    for i in range(num_trainers):
        for t in range(num_topics):
            score = int(prefs[i][t] * SCALING) + (25 - ranks[i][t])
            backup_score = int(prefs[i][t] * BACKUP_SCALING)
            
            objective_terms.append(teach_home[i, t] * score)
            objective_terms.append(teach_away[i, t] * score)
            objective_terms.append(is_backup[i, t] * backup_score)

    max_away = model.NewIntVar(0, num_topics, 'max_away')
    model.AddMaxEquality(max_away, trainer_away_counts)
    
    objective_terms.append(max_away * -50000) 
    for count_var in trainer_away_counts: objective_terms.append(count_var * -1000)

    model.Maximize(sum(objective_terms))

    # ==========================================
    # 4. SOLVE & OUTPUT
    # ==========================================
    print("Solving...")
    solver = cp_model.CpSolver()
    solver.parameters.num_search_workers = 8
    
    status = solver.Solve(model)

    if status == cp_model.OPTIMAL or status == cp_model.FEASIBLE:
        print("Solution Found!")
        
        schedule_grid_detailed = [["" for _ in range(num_topics)] for _ in range(num_trainers)]
        schedule_grid_simple = [["" for _ in range(num_topics)] for _ in range(num_trainers)]
        
        stats_lec_avg, stats_backup_avg = [], []
        stats_lec, stats_away, stats_backup = [], [], []
        
        # New counters to verify assignment fairness
        assignee_role_counts = {trainer_names[i]: 0 for i in assignee_indices}
        reviewer_role_counts = {trainer_names[i]: 0 for i in reviewer_indices}

        for t in range(num_topics):
            home_teachers = [i for i in range(num_trainers) if solver.Value(teach_home[i, t])]
            away_teachers = [i for i in range(num_trainers) if solver.Value(teach_away[i, t])]
            backup_teachers = [i for i in range(num_trainers) if solver.Value(is_backup[i, t])]
            
            assignee_idx = [i for i in assignee_indices if solver.Value(is_main_assignee[i, t])][0]
            reviewer_idx = [i for i in reviewer_indices if solver.Value(is_main_reviewer[i, t])][0]
            
            # Record counts
            assignee_role_counts[trainer_names[assignee_idx]] += 1
            reviewer_role_counts[trainer_names[reviewer_idx]] += 1
            
            taken_rooms = set()
            for i in home_teachers:
                room = source_classes[i]
                taken_rooms.add(room)
                
                txt_det = f"Room {room} (Home) - Rank {ranks[i][t]}"
                if i == assignee_idx: txt_det += " [★ ASSIGNEE]"
                if i == reviewer_idx: txt_det += " [♦ REVIEWER]"
                schedule_grid_detailed[i][t] = txt_det
                
                txt_sim = f"Group {room}"
                if i == assignee_idx: txt_sim = "★ " + txt_sim
                if i == reviewer_idx: txt_sim = "♦ " + txt_sim
                schedule_grid_simple[i][t] = txt_sim
            
            all_rooms = set(unique_classes)
            empty_rooms = sorted(list(all_rooms - taken_rooms))
            
            for idx, i in enumerate(away_teachers):
                room = empty_rooms[idx]
                
                txt_det = f"Room {room} (Away) - Rank {ranks[i][t]}"
                if i == assignee_idx: txt_det += " [★ ASSIGNEE]"
                if i == reviewer_idx: txt_det += " [♦ REVIEWER]"
                schedule_grid_detailed[i][t] = txt_det
                
                txt_sim = f"Group {room}*"
                if i == assignee_idx: txt_sim = "★ " + txt_sim
                if i == reviewer_idx: txt_sim = "♦ " + txt_sim
                schedule_grid_simple[i][t] = txt_sim
                
            for i in backup_teachers:
                schedule_grid_detailed[i][t] = f"BACKUP - Rank {ranks[i][t]}"
                schedule_grid_simple[i][t] = "Backup"

        for i in range(num_trainers):
            lec_ranks = []
            backup_ranks = []
            away_c = 0
            lec_c = 0
            back_c = 0
            
            for t in range(num_topics):
                if solver.Value(is_teaching[i, t]):
                    lec_ranks.append(ranks[i][t])
                    lec_c += 1
                    if solver.Value(teach_away[i, t]): away_c += 1
                
                if solver.Value(is_backup[i, t]):
                    backup_ranks.append(ranks[i][t])
                    back_c += 1
            
            if lec_ranks: stats_lec_avg.append(round(sum(lec_ranks)/len(lec_ranks), 2))
            else: stats_lec_avg.append(0)
                
            if backup_ranks: stats_backup_avg.append(round(sum(backup_ranks)/len(backup_ranks), 2))
            else: stats_backup_avg.append(0)
                
            stats_lec.append(lec_c)
            stats_away.append(away_c)
            stats_backup.append(back_c)

        # Print fairness verification to terminal
        print("\n--- Fairness Verification ---")
        print("Main Assignee Load:")
        for name, count in assignee_role_counts.items(): print(f"  {name}: {count} topics")
        print("Main Reviewer Load:")
        for name, count in reviewer_role_counts.items(): print(f"  {name}: {count} topics")
        print("-----------------------------\n")

        df_detailed = pd.DataFrame(schedule_grid_detailed, index=trainer_names, columns=topic_names)
        df_detailed.insert(0, "Avg Backup Rank", stats_backup_avg)
        df_detailed.insert(0, "Avg Lecture Rank", stats_lec_avg)
        df_detailed.insert(0, "Backups Assigned", stats_backup)
        df_detailed.insert(0, "Away Lectures", stats_away)
        df_detailed.insert(0, "Lecture Count", stats_lec)
        df_detailed.insert(0, "Source Class", source_classes)
        
        df_simple = pd.DataFrame(schedule_grid_simple, index=trainer_names, columns=topic_names)
        df_simple.insert(0, "Source Class", source_classes)

        with pd.ExcelWriter(output_file, engine='xlsxwriter') as writer:
            df_detailed.to_excel(writer, sheet_name='Detailed Schedule')
            df_simple.to_excel(writer, sheet_name='Simplified Schedule')
            
        print(f"Saved to {output_file} with Detailed and Simplified tabs.")
        
    else:
        print("No solution found. Constraints might be too tight.")

def create_robust_dummy_data(filename):
    num_tr = 21
    num_top = 25
    names = [f"Trainer_{i+1}" for i in range(num_tr)]
    
    names[0], names[1], names[2] = "Nahom Elias", "Omer Haydar", "Omphile James Matsobe"
    names[3], names[4], names[5], names[6] = "Aelaf", "Dureti", "Fenet", "Kidus Asebe"
    
    classes = []
    for c in range(1, 6): classes.extend([f"Class_{c}"] * 3)
    for c in range(6, 9): classes.extend([f"Class_{c}"] * 2)
    
    data = np.random.uniform(0.1, 1.0, size=(num_tr, num_top)).round(2)
    df = pd.DataFrame(data, columns=[f"Topic_{t+1}" for t in range(num_top)])
    df.insert(0, "Source Class", classes)
    df.insert(0, "Trainer Name", names)
    df.to_excel(filename, index=False)
    print(f"Created dummy file: {filename}")

if __name__ == "__main__":
    solve_schedule_robust()
