import json
from pathlib import Path
from typing import Dict, List
import difflib


def load_json(file_path):
    """Load JSON file"""
    with open(file_path, 'r', encoding='utf-8') as f:
        return json.load(f)


def normalize_value(value):
    """Normalize value for comparison"""
    if value is None:
        return ""
    return str(value).strip().lower().replace(" ", "")


def calculate_string_similarity(str1, str2):
    """Calculate similarity ratio between two strings"""
    str1_norm = normalize_value(str1)
    str2_norm = normalize_value(str2)
    
    if str1_norm == str2_norm:
        return 1.0
    
    # Use sequence matcher for partial match scoring
    return difflib.SequenceMatcher(None, str1_norm, str2_norm).ratio()


def compare_bills(extracted_data, ground_truth_data):
    """Compare extracted data with ground truth"""
    
    # Create lookup by image filename
    extracted_dict = {item['image_file']: item for item in extracted_data if 'image_file' in item}
    ground_truth_dict = {item['image_file']: item for item in ground_truth_data if 'image_file' in item}
    
    # Fields to compare (excluding metadata)
    fields_to_compare = [
        'party_name', 'bill_no', 'date', 'part_no', 
        'part_size', 'strip_qty', 'final_rate', 'qty', 'amount'
    ]
    
    results = []
    field_stats = {field: {'exact_match': 0, 'partial_match': 0, 'no_match': 0, 'total': 0, 'similarity_scores': []} 
                   for field in fields_to_compare}
    
    # Compare each bill
    for image_file in ground_truth_dict.keys():
        if image_file not in extracted_dict:
            print(f"⚠️  Warning: {image_file} not found in extracted results")
            continue
        
        extracted = extracted_dict[image_file]
        ground_truth = ground_truth_dict[image_file]
        
        bill_result = {
            'image_file': image_file,
            'fields': {}
        }
        
        # Compare each field
        for field in fields_to_compare:
            extracted_value = extracted.get(field, '')
            truth_value = ground_truth.get(field, '')
            
            similarity = calculate_string_similarity(extracted_value, truth_value)
            
            is_exact_match = similarity == 1.0
            is_partial_match = similarity >= 0.8 and similarity < 1.0
            
            bill_result['fields'][field] = {
                'extracted': extracted_value,
                'ground_truth': truth_value,
                'similarity': round(similarity, 3),
                'match': 'exact' if is_exact_match else ('partial' if is_partial_match else 'no')
            }
            
            # Update stats
            field_stats[field]['total'] += 1
            field_stats[field]['similarity_scores'].append(similarity)
            
            if is_exact_match:
                field_stats[field]['exact_match'] += 1
            elif is_partial_match:
                field_stats[field]['partial_match'] += 1
            else:
                field_stats[field]['no_match'] += 1
        
        results.append(bill_result)
    
    return results, field_stats


def print_summary_report(field_stats):
    """Print detailed accuracy summary"""
    
    print("\n" + "="*80)
    print("📊 ACCURACY SUMMARY REPORT")
    print("="*80 + "\n")
    
    total_bills = field_stats[list(field_stats.keys())[0]]['total']
    print(f"Total Bills Compared: {total_bills}\n")
    
    print(f"{'Field':<15} {'Exact Match':<15} {'Partial Match':<15} {'No Match':<15} {'Avg Similarity':<15}")
    print("-"*80)
    
    overall_exact = 0
    overall_partial = 0
    overall_no = 0
    overall_similarity = 0
    
    for field, stats in field_stats.items():
        exact = stats['exact_match']
        partial = stats['partial_match']
        no = stats['no_match']
        total = stats['total']
        avg_similarity = sum(stats['similarity_scores']) / len(stats['similarity_scores']) if stats['similarity_scores'] else 0
        
        exact_pct = (exact / total * 100) if total > 0 else 0
        partial_pct = (partial / total * 100) if total > 0 else 0
        no_pct = (no / total * 100) if total > 0 else 0
        
        print(f"{field:<15} {exact:>3} ({exact_pct:>5.1f}%)   {partial:>3} ({partial_pct:>5.1f}%)   {no:>3} ({no_pct:>5.1f}%)   {avg_similarity:>6.1%}")
        
        overall_exact += exact
        overall_partial += partial
        overall_no += no
        overall_similarity += avg_similarity
    
    print("-"*80)
    
    # Overall statistics
    total_fields = sum(stats['total'] for stats in field_stats.values())
    overall_exact_pct = (overall_exact / total_fields * 100) if total_fields > 0 else 0
    overall_partial_pct = (overall_partial / total_fields * 100) if total_fields > 0 else 0
    overall_no_pct = (overall_no / total_fields * 100) if total_fields > 0 else 0
    overall_avg_similarity = overall_similarity / len(field_stats) if field_stats else 0
    
    print(f"{'OVERALL':<15} {overall_exact:>3} ({overall_exact_pct:>5.1f}%)   {overall_partial:>3} ({overall_partial_pct:>5.1f}%)   {overall_no:>3} ({overall_no_pct:>5.1f}%)   {overall_avg_similarity:>6.1%}")
    
    print("\n" + "="*80)
    print(f"🎯 Overall Accuracy: {overall_exact_pct:.1f}% (Exact Match)")
    print(f"📈 Combined Accuracy: {overall_exact_pct + overall_partial_pct:.1f}% (Exact + Partial)")
    print(f"📊 Average Similarity Score: {overall_avg_similarity:.1%}")
    print("="*80 + "\n")


def print_detailed_errors(comparison_results):
    """Print detailed error analysis"""
    
    print("\n" + "="*80)
    print("🔍 DETAILED ERROR ANALYSIS")
    print("="*80 + "\n")
    
    for bill in comparison_results:
        errors = [(field, data) for field, data in bill['fields'].items() if data['match'] != 'exact']
        
        if errors:
            print(f"📄 {bill['image_file']}")
            for field, data in errors:
                print(f"   {field}:")
                print(f"      Extracted    : '{data['extracted']}'")
                print(f"      Ground Truth : '{data['ground_truth']}'")
                print(f"      Similarity   : {data['similarity']:.1%}")
                print(f"      Match Type   : {data['match']}")
            print()


def save_comparison_report(comparison_results, field_stats, output_file='accuracy_report.json'):
    """Save detailed comparison report to JSON"""
    
    report = {
        'summary': {},
        'field_statistics': {},
        'detailed_results': comparison_results
    }
    
    # Calculate summary stats
    total_fields = sum(stats['total'] for stats in field_stats.values())
    overall_exact = sum(stats['exact_match'] for stats in field_stats.values())
    overall_partial = sum(stats['partial_match'] for stats in field_stats.values())
    
    report['summary'] = {
        'total_bills': field_stats[list(field_stats.keys())[0]]['total'],
        'total_fields_compared': total_fields,
        'exact_matches': overall_exact,
        'partial_matches': overall_partial,
        'exact_match_percentage': round(overall_exact / total_fields * 100, 2) if total_fields > 0 else 0,
        'combined_accuracy': round((overall_exact + overall_partial) / total_fields * 100, 2) if total_fields > 0 else 0
    }
    
    # Add field statistics
    for field, stats in field_stats.items():
        avg_similarity = sum(stats['similarity_scores']) / len(stats['similarity_scores']) if stats['similarity_scores'] else 0
        report['field_statistics'][field] = {
            'exact_match': stats['exact_match'],
            'partial_match': stats['partial_match'],
            'no_match': stats['no_match'],
            'total': stats['total'],
            'exact_match_percentage': round(stats['exact_match'] / stats['total'] * 100, 2) if stats['total'] > 0 else 0,
            'average_similarity': round(avg_similarity, 3)
        }
    
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(report, f, indent=2, ensure_ascii=False)
    
    print(f"💾 Detailed report saved to: {output_file}")


def main():
    # ============ CONFIG ============
    EXTRACTED_FILE = "extracted_bills.json"  # Your OCR results
    GROUND_TRUTH_FILE = "combined.json"      # Ground truth values
    OUTPUT_REPORT = "comparison_report.json"   # Detailed report output
    SHOW_ERRORS = True                       # Show detailed errors
    # ================================
    
    print("="*80)
    print("🔍 OCR ACCURACY CALCULATOR")
    print("="*80)
    
    # Load data
    try:
        print(f"\n📂 Loading extracted results from: {EXTRACTED_FILE}")
        extracted_data = load_json(EXTRACTED_FILE)
        print(f"   ✓ Loaded {len(extracted_data)} extracted bills")
        
        print(f"\n📂 Loading ground truth from: {GROUND_TRUTH_FILE}")
        ground_truth_data = load_json(GROUND_TRUTH_FILE)
        print(f"   ✓ Loaded {len(ground_truth_data)} ground truth bills")
        
    except FileNotFoundError as e:
        print(f"\n❌ Error: File not found - {e}")
        print("\nMake sure both files exist:")
        print(f"   - {EXTRACTED_FILE}")
        print(f"   - {GROUND_TRUTH_FILE}")
        return
    
    # Compare bills
    print(f"\n🔄 Comparing extracted values with ground truth...\n")
    comparison_results, field_stats = compare_bills(extracted_data, ground_truth_data)
    
    # Print summary report
    print_summary_report(field_stats)
    
    # Print detailed errors if enabled
    if SHOW_ERRORS:
        print_detailed_errors(comparison_results)
    
    # Save detailed report
    save_comparison_report(comparison_results, field_stats, OUTPUT_REPORT)
    
    print("\n✅ Analysis complete!")


if __name__ == "__main__":
    main()













# """
# Simple OCR Accuracy Calculator
# Compare extracted OCR results with ground truth
# """

# import json
# from pathlib import Path


# def load_json(file_path):
#     """Load JSON file"""
#     with open(file_path, 'r', encoding='utf-8') as f:
#         return json.load(f)


# def normalize_value(value):
#     """Normalize value for comparison"""
#     if value is None:
#         return ""
#     return str(value).strip().lower().replace(" ", "")


# def is_match(extracted, ground_truth):
#     """Check if extracted value matches ground truth"""
#     return normalize_value(extracted) == normalize_value(ground_truth)


# def calculate_accuracy(extracted_data, ground_truth_data):
#     """Calculate accuracy by comparing extracted data with ground truth"""
    
#     # Create lookup by image filename
#     extracted_dict = {item['image_file']: item for item in extracted_data if 'image_file' in item}
#     ground_truth_dict = {item['image_file']: item for item in ground_truth_data if 'image_file' in item}
    
#     # Fields to compare
#     fields = ['party_name', 'bill_no', 'date', 'part_no', 'part_size', 'strip_qty', 'final_rate', 'qty', 'amount']
    
#     # Initialize counters
#     field_accuracy = {field: {'correct': 0, 'total': 0} for field in fields}
    
#     comparison_results = []
    
#     # Compare each bill
#     for image_file in ground_truth_dict.keys():
#         if image_file not in extracted_dict:
#             print(f"⚠️  {image_file} not found in extracted results")
#             continue
        
#         extracted = extracted_dict[image_file]
#         ground_truth = ground_truth_dict[image_file]
        
#         bill_comparison = {
#             'image_file': image_file,
#             'fields': {}
#         }
        
#         # Compare each field
#         for field in fields:
#             extracted_val = extracted.get(field, '')
#             truth_val = ground_truth.get(field, '')
            
#             match = is_match(extracted_val, truth_val)
            
#             bill_comparison['fields'][field] = {
#                 'ground_truth': truth_val,
#                 'extracted': extracted_val,
#                 'correct': match
#             }
            
#             # Update accuracy counters
#             field_accuracy[field]['total'] += 1
#             if match:
#                 field_accuracy[field]['correct'] += 1
        
#         comparison_results.append(bill_comparison)
    
#     return comparison_results, field_accuracy


# def print_accuracy_table(field_accuracy):
#     """Print accuracy table"""
    
#     print("\n" + "="*60)
#     print("📊 ACCURACY TABLE")
#     print("="*60)
    
#     print(f"\n{'Field':<15} {'Correct':<15} {'Total':<15} {'Accuracy':<15}")
#     print("-"*60)
    
#     total_correct = 0
#     total_fields = 0
    
#     for field, stats in field_accuracy.items():
#         correct = stats['correct']
#         total = stats['total']
#         accuracy = (correct / total * 100) if total > 0 else 0
        
#         print(f"{field:<15} {correct:<15} {total:<15} {accuracy:.1f}%")
        
#         total_correct += correct
#         total_fields += total
    
#     print("-"*60)
    
#     overall_accuracy = (total_correct / total_fields * 100) if total_fields > 0 else 0
#     print(f"{'OVERALL':<15} {total_correct:<15} {total_fields:<15} {overall_accuracy:.1f}%")
    
#     print("="*60 + "\n")


# def save_simple_report(comparison_results, field_accuracy, output_file='comparison_report.json'):
#     """Save simplified comparison report"""
    
#     # Calculate overall accuracy
#     total_correct = sum(stats['correct'] for stats in field_accuracy.values())
#     total_fields = sum(stats['total'] for stats in field_accuracy.values())
#     overall_accuracy = round((total_correct / total_fields * 100), 2) if total_fields > 0 else 0
    
#     # Build accuracy table
#     accuracy_table = {}
#     for field, stats in field_accuracy.items():
#         accuracy = round((stats['correct'] / stats['total'] * 100), 2) if stats['total'] > 0 else 0
#         accuracy_table[field] = {
#             'correct': stats['correct'],
#             'total': stats['total'],
#             'accuracy_percentage': accuracy
#         }
    
#     accuracy_table['overall'] = {
#         'correct': total_correct,
#         'total': total_fields,
#         'accuracy_percentage': overall_accuracy
#     }
    
#     # Build report
#     report = {
#         'accuracy_table': accuracy_table,
#         'comparisons': comparison_results
#     }
    
#     with open(output_file, 'w', encoding='utf-8') as f:
#         json.dump(report, f, indent=2, ensure_ascii=False)
    
#     print(f"💾 Report saved to: {output_file}")


# def main():
#     # ============ CONFIG ============
#     EXTRACTED_FILE = "extracted_bills.json"
#     GROUND_TRUTH_FILE = "combined.json"
#     OUTPUT_FILE = "comparison_report.json"
#     # ================================
    
#     print("="*60)
#     print("🔍 OCR ACCURACY CALCULATOR")
#     print("="*60)
    
#     # Load data
#     try:
#         print(f"\n📂 Loading files...")
#         extracted_data = load_json(EXTRACTED_FILE)
#         ground_truth_data = load_json(GROUND_TRUTH_FILE)
#         print(f"   ✓ Extracted: {len(extracted_data)} bills")
#         print(f"   ✓ Ground truth: {len(ground_truth_data)} bills")
        
#     except FileNotFoundError as e:
#         print(f"\n❌ Error: {e}")
#         return
    
#     # Calculate accuracy
#     print(f"\n🔄 Comparing values...")
#     comparison_results, field_accuracy = calculate_accuracy(extracted_data, ground_truth_data)
    
#     # Print accuracy table
#     print_accuracy_table(field_accuracy)
    
#     # Save report
#     save_simple_report(comparison_results, field_accuracy, OUTPUT_FILE)
    
#     print("✅ Done!\n")


# if __name__ == "__main__":
#     main()


