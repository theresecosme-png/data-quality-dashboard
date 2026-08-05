import streamlit as st
import pandas as pd
import plotly.express as px

# Set up the dashboard layout
st.set_page_config(page_title="Data Quality Dashboard", page_icon="📊", layout="wide")

# --- CUSTOM CSS FOR SHADOW BOXES ---
st.markdown("""
<style>
div[data-testid="stMetric"] {
    background-color: #ffffff;
    border: 1px solid #e6e6e6;
    padding: 15px 20px;
    border-radius: 8px;
    box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.1), 0 2px 4px -1px rgba(0, 0, 0, 0.06);
}
@media (prefers-color-scheme: dark) {
    div[data-testid="stMetric"] {
        background-color: #262730;
        border: 1px solid #33343d;
        box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.5), 0 2px 4px -1px rgba(0, 0, 0, 0.3);
    }
}
</style>
""", unsafe_allow_html=True)

st.title("📊 Data Quality Scorecard & Anomalies Dashboard")

uploaded_files = st.file_uploader("Upload your dataset(s) (CSV or Excel)", type=['csv', 'xlsx', 'xls'], accept_multiple_files=True)

def analyze_data(uploaded_file):
    # 1. Load the file
    try:
        if uploaded_file.name.endswith('.csv'):
            try:
                # Try standard UTF-8 first
                df = pd.read_csv(uploaded_file, low_memory=False, encoding='utf-8')
            except UnicodeDecodeError:
                # If it crashes due to encoding, rewind the file to the start
                uploaded_file.seek(0)
                # Try again with the standard Windows/Excel encoding
                df = pd.read_csv(uploaded_file, low_memory=False, encoding='latin1')
        else:
            df = pd.read_excel(uploaded_file)
    except Exception as e:
        st.error(f"Error loading file {uploaded_file.name}: {e}")
        st.stop()

    total_rows = len(df)
    total_cols = len(df.columns)
    total_cells = total_rows * total_cols
    
    # --- ERROR TRACKERS ---
    date_error_mask = pd.Series(False, index=df.index)
    amount_error_mask = pd.Series(False, index=df.index)
    sci_notation_mask = pd.Series(False, index=df.index)

    # --- ROW-LEVEL ERROR TRACKERS ---
    date_error_mask = pd.Series(False, index=df.index)
    amount_error_mask = pd.Series(False, index=df.index)
    sci_notation_mask = pd.Series(False, index=df.index)
    dummy_test_mask = pd.Series(False, index=df.index)
    duplicate_mask = df.duplicated(keep=False)
    null_mask = df.isnull().any(axis=1)

    # --- CELL-LEVEL ERROR TRACKERS (For Highlighting) ---
    date_error_idx = {}
    amount_error_idx = {}
    sci_error_idx = {}
    dummy_error_idx = {}
    
    # NEW: Tracker for dummy/test accounts
    dummy_test_mask = pd.Series(False, index=df.index)
    
    duplicate_mask = df.duplicated(keep=False)
    null_mask = df.isnull().any(axis=1)

    # --- SECTION 1: OVERALL DATA SCORECARDS ---
    st.markdown("### 📌 Overall Dataset Scorecards")
    col1, col2, col3 = st.columns(3)
    
    col1.metric("Total Rows", f"{total_rows:,}")
    col2.metric("Total Columns", f"{total_cols}")
    
    duplicates_count = df.duplicated().sum()
    dup_percent = (duplicates_count / total_rows) * 100 if total_rows > 0 else 0
    col3.metric("Duplicate Rows", f"{duplicates_count:,}", f"{dup_percent:.2f}%", delta_color="inverse")
    
    # total_nulls = df.isnull().sum().sum()
    # null_percent = (total_nulls / total_cells) * 100 if total_cells > 0 else 0
    # col4.metric("Total Null Cells", f"{total_nulls:,}", f"{null_percent:.2f}%", delta_color="inverse")

    st.divider()

    # --- SECTION 2: NULL VALUES VISUALIZATION ---
    st.markdown("### 🕳️ Null Values Analysis")
    null_counts = df.isnull().sum().reset_index()
    null_counts.columns = ['Column', 'Null Count']
    null_counts = null_counts[null_counts['Null Count'] > 0].sort_values(by='Null Count', ascending=False)

    if not null_counts.empty:
        fig_nulls = px.bar(
            null_counts, x='Column', y='Null Count', text='Null Count',
            title="Null Values by Column", color='Null Count', color_continuous_scale='Reds'
        )
        fig_nulls.update_traces(textposition='outside')
        st.plotly_chart(fig_nulls, use_container_width=True)
    else:
        st.success("No null values found in the dataset! 🎉")

    st.divider()

    # --- SECTION 3: DATE ANOMALIES ---
    st.markdown("### 📅 Date Format & Year Anomalies")
    date_cols = [col for col in df.columns if 'date' in col.lower()]
    
    if not date_cols:
        st.info("No columns with 'date' in the name found.")
    else:
        date_data = []
        for col in date_cols:
            non_null_series = df[col].dropna()
            
            year_0001_mask = non_null_series.astype(str).str.startswith('0001')
            parsed_dates = pd.to_datetime(non_null_series, errors='coerce')
            invalid_dates_mask = parsed_dates.isna()
            
            year_0001_count = year_0001_mask.sum()
            invalid_formats_only = max(0, invalid_dates_mask.sum() - year_0001_count)
            
            if (year_0001_count + invalid_formats_only) > 0:
                date_data.append({
                    'Column': col, 
                    'Invalid Formats': invalid_formats_only,
                    'Year 0001 Anomalies': year_0001_count
                })
            
            # Track errors for highlights
            error_indices = non_null_series.index[year_0001_mask | invalid_dates_mask]
            date_error_mask.loc[error_indices] = True
            date_error_idx[col] = error_indices
            
        date_df = pd.DataFrame(date_data)
        if not date_df.empty:
            date_df_melted = date_df.melt(id_vars='Column', var_name='Anomaly Type', value_name='Count')
            date_df_melted = date_df_melted[date_df_melted['Count'] > 0]
            fig_dates = px.bar(
                date_df_melted, x='Column', y='Count', color='Anomaly Type', barmode='group',
                title="Date Anomalies per Column", text='Count',
                color_discrete_map={'Invalid Formats': '#EF553B', 'Year 0001 Anomalies': '#636EFA'}
            )
            fig_dates.update_traces(textposition='outside')
            st.plotly_chart(fig_dates, use_container_width=True)
        else:
            st.success("No date anomalies found! 🎉")

    st.divider()

    # --- SECTION 4: AMOUNT SCORECARDS & ANOMALIES ---
    st.markdown("### 💰 Amount Scorecards & Anomalies")
    amount_keywords = ['amount', 'price', 'cost', 'total', 'revenue', 'salary','vat','fee']
    amount_cols = [col for col in df.columns if any(kw in col.lower() for kw in amount_keywords)]
    
    if not amount_cols:
        st.info("No amount-related columns found (based on keywords).")
    else:
        for col in amount_cols:
            
            is_null_mask = df[col].isna()
            null_count = is_null_mask.sum()
            
            non_null_series = df[col].dropna()
            
            if non_null_series.dtype == 'object':
                cleaned_series = non_null_series.astype(str).str.replace(r'[₱,\s]', '', regex=True)
                parsed_amounts = pd.to_numeric(cleaned_series, errors='coerce')
            else:
                parsed_amounts = pd.to_numeric(non_null_series, errors='coerce')

            invalid_amounts_mask = parsed_amounts.isna()
            #invalid_amounts_count = invalid_amounts_mask.sum()
            valid_total = parsed_amounts.sum()
            
            error_indices = non_null_series.index[invalid_amounts_mask]
            amount_error_mask.loc[error_indices] = True
            amount_error_mask.loc[is_null_mask] = True
            
            st.markdown(f"**Column: {col}**")
            amt_col1, amt_col3 = st.columns(2)
            amt_col1.metric(label="Total Valid Amount", value=f"₱{valid_total:,.2f}")
            #amt_col2.metric(label="Invalid Amount Formats", value=f"{invalid_amounts_count:,}", delta_color="inverse")
            amt_col3.metric(label="Nulls (Rule: Must be 0)", value=f"{null_count:,}", delta_color="inverse")
            st.write("")
            
    st.divider()

    # --- SECTION 5: SCIENTIFIC NOTATION CHECK ---
    st.markdown("### 🔬 Scientific Notation Anomalies")
    sci_not_data = []
    sci_pattern = r'^\s*[+-]?\d+(?:\.\d+)?[eE][+-]?\d+\s*$'
    
    for col in df.columns:
        non_null_series = df[col].dropna()
        if not non_null_series.empty:
            is_sci_not = non_null_series.astype(str).str.match(sci_pattern)
            sci_count = is_sci_not.sum()
            
            if sci_count > 0:
                sci_not_data.append({'Column': col, 'Count': sci_count})
                sci_indices = non_null_series.index[is_sci_not]
                sci_notation_mask.loc[sci_indices] = True
                sci_error_idx[col] = sci_indices
                
    if sci_not_data:
        sci_df = pd.DataFrame(sci_not_data).sort_values(by='Count', ascending=False)
        fig_sci = px.bar(
            sci_df, x='Column', y='Count', text='Count',
            title="Scientific Notation Found by Column", 
            color='Count', color_continuous_scale='Purples'
        )
        fig_sci.update_traces(textposition='outside')
        st.plotly_chart(fig_sci, use_container_width=True)
    else:
        st.success("No scientific notation anomalies found in the dataset! 🎉")

    st.divider()

    # --- SECTION 6: DUMMY & TEST ACCOUNTS ---
    st.markdown("### 🧪 Dummy & Test Data Identification")
    dummy_test_data = []
    
    # Just the words themselves. (DUMMY is technically covered by DUM, but safe to keep)
    dummy_pattern = r'DUM|DUMMY|TEST' 
    
    for col in df.columns:
        # Check both standard objects and PyArrow string types
        if df[col].dtype == 'object' or df[col].dtype.name.startswith('string'):
            non_null_series = df[col].dropna()
            if not non_null_series.empty:
                # NEW: case=False handles the case insensitivity much better with PyArrow
                is_dummy = non_null_series.astype(str).str.contains(dummy_pattern, case=False, regex=True)
                dummy_count = is_dummy.sum()
                
                if dummy_count > 0:
                    dummy_test_data.append({'Column': col, 'Count': dummy_count})
                    dummy_indices = non_null_series.index[is_dummy]
                    dummy_test_mask.loc[dummy_indices] = True
                    dummy_error_idx[col] = dummy_indices
                    
    if dummy_test_data:
        dummy_df = pd.DataFrame(dummy_test_data).sort_values(by='Count', ascending=False)
        fig_dummy = px.bar(
            dummy_df, x='Column', y='Count', text='Count',
            title="Dummy / Test Data Found by Column", 
            color='Count', color_continuous_scale='Teal'
        )
        fig_dummy.update_traces(textposition='outside')
        st.plotly_chart(fig_dummy, use_container_width=True)
    else:
        st.success("No Dummy or Test accounts found in the dataset! 🎉")



    # Master Error Tracker Update
    master_error_mask = duplicate_mask | null_mask | date_error_mask | amount_error_mask | sci_notation_mask | dummy_test_mask

    # --- CELL HIGHLIGHTING FUNCTION ---
    def highlight_cells(subset_df):
        """Applies background colors to specific cells that triggered anomalies."""
        # Create an empty dataframe with the same shape to hold CSS strings
        styles = pd.DataFrame('', index=subset_df.index, columns=subset_df.columns)
        
        # 1. Nulls (Light Red)
        styles[subset_df.isna()] = 'background-color: #ffe6e6; color: #a30000;'
        
        # 2. Date Errors (Orange)
        for col, indices in date_error_idx.items():
            if col in subset_df.columns:
                styles.loc[subset_df.index.intersection(indices), col] = 'background-color: #ffe0b2; color: #e65100;'
                
        # 3. Amount Errors (Pink)
        for col, indices in amount_error_idx.items():
            if col in subset_df.columns:
                styles.loc[subset_df.index.intersection(indices), col] = 'background-color: #ffcdd2; color: #c62828;'
                
        # 4. Sci Notation (Purple)
        for col, indices in sci_error_idx.items():
            if col in subset_df.columns:
                styles.loc[subset_df.index.intersection(indices), col] = 'background-color: #e1bee7; color: #4a148c;'
                
        # 5. Dummy/Test Data (Teal)
        for col, indices in dummy_error_idx.items():
            if col in subset_df.columns:
                styles.loc[subset_df.index.intersection(indices), col] = 'background-color: #b2dfdb; color: #004d40;'
                
        return styles

    st.divider()

    # --- SECTION 7: DISPLAY DATA & ANOMALIES TABS ---
    with st.expander(f"🔍 View Datasets & Issues for {uploaded_file.name}", expanded=True):
        st.markdown("**Color Legend:** 🟥 Missing Data | 🟧 Date Error | 🌸 Amount Error | 🟪 Sci Notation | 🟩 Dummy/Test")
        
        tab1, tab2, tab3, tab4, tab5, tab6 = st.tabs([
            "🚨 All Problematic Rows", 
            "📅 Date Errors", 
            "💰 Amount Errors",
            "🔬 Scientific Notation",
            "🧪 Dummy/Test Data",
            "📄 Raw Data"
        ])
        
        with tab1:
            if master_error_mask.any():
                st.error(f"Found **{master_error_mask.sum():,}** rows with at least one issue. Showing up to 1,000:")
                subset = df[master_error_mask].head(1000)
                st.dataframe(subset.style.apply(highlight_cells, axis=None), use_container_width=True)
            else:
                st.success("Clean dataset! No issues found.")
                
        with tab2:
            if date_error_mask.any():
                st.warning(f"Found **{date_error_mask.sum():,}** rows with date formatting or '0001' issues. Showing up to 1,000:")
                subset = df[date_error_mask].head(1000)
                st.dataframe(subset.style.apply(highlight_cells, axis=None), use_container_width=True)
            else:
                st.success("No date anomalies found.")
                
        with tab3:
            if amount_error_mask.any():
                st.warning(f"Found **{amount_error_mask.sum():,}** rows with invalid amount formats OR missing values (NULL) that should be 0. Showing up to 1,000:")
                subset = df[amount_error_mask].head(1000)
                st.dataframe(subset.style.apply(highlight_cells, axis=None), use_container_width=True)
            else:
                st.success("No amount anomalies found.")
                
        with tab4:
            if sci_notation_mask.any():
                st.warning(f"Found **{sci_notation_mask.sum():,}** rows containing scientific notation (e.g. 1.23E+11). Showing up to 1,000:")
                subset = df[sci_notation_mask].head(1000)
                st.dataframe(subset.style.apply(highlight_cells, axis=None), use_container_width=True)
            else:
                st.success("No scientific notation found.")
                
        with tab5:
            if dummy_test_mask.any():
                st.warning(f"Found **{dummy_test_mask.sum():,}** rows containing 'DUM', 'DUMMY', or 'TEST'. Showing up to 1,000:")
                subset = df[dummy_test_mask].head(1000)
                st.dataframe(subset.style.apply(highlight_cells, axis=None), use_container_width=True)
            else:
                st.success("No dummy or test data found.")
                
        with tab6:
            st.info(f"Previewing the first 1,000 rows out of {total_rows:,} total rows.")
            subset = df.head(1000)
            st.dataframe(subset.style.apply(highlight_cells, axis=None), use_container_width=True)

# --- DYNAMIC TABS FOR MULTIPLE FILES ---
if uploaded_files:
    file_names = [file.name for file in uploaded_files]
    tabs = st.tabs(file_names)
    
    for tab, file in zip(tabs, uploaded_files):
        with tab:
            analyze_data(file)

###  streamlit run C:\Users\therese.cosme\Documents\_Files\QA_Dashboard\app.py --server.maxMessageSize 500 --server.maxUploadSize 2000