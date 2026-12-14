
import streamlit as st
import pandas as pd
import plotly.express as px
import json
import plotly.graph_objects as go
from pathlib import Path
# No utils imports required on this page

st.set_page_config(
    page_title="Data Mining Insights | Gift Galore",
    page_icon="🤖",
    layout="wide"
)

BASE_DIR = Path(__file__).parent.parent
REPORTS_DIR = BASE_DIR / "reports"

# Page Styling
st.markdown("""
<style>
    .stApp {
        background-color: #F5EFE6;
        color: #593B32;
    }

    h1, h2, h3, p, label {
        color: #593B32 !important;
    }

    div[data-testid="stMetric"] {
        background-color: #FFFFFF;
        border: 1px solid #E8D8C3;
        padding: 15px;
        border-radius: 12px;
    }
</style>
""", unsafe_allow_html=True)

# Page Header
st.title("Data Mining Insights")

st.markdown(
    "Explore predictive analytics, customer segmentation, "
    "and product association patterns generated from Stage 5."
)

st.markdown("---")

st.info(
    "Data Mining Insights – Discover customer behavior, "
    "predictive patterns, and product relationships."
)
st.caption(
    "All predictive models, clustering results, and association rules "
    "are based on the original Stage 5 analysis. "
    "These results remain fixed and are not affected by dashboard filters."
)

st.markdown("---")


# 1. Classification Model Performance

st.header("Classification Model Performance")

classification_file = REPORTS_DIR / "classification_model_comparison.csv"
classification_data = pd.DataFrame()

if classification_file.exists():

    classification_data = pd.read_csv(classification_file)

    st.subheader("Model Comparison")

    st.dataframe(
        classification_data,
        use_container_width=True,
        hide_index=True
    )

else:
    st.error("Classification model comparison report was not found.")


# Classification Metrics Comparison

st.subheader("Classification Metrics Comparison")

metric_columns = [
    "accuracy",
    "precision",
    "recall",
    "f1",
    "roc_auc",
    "pr_auc"
]

available_metrics = [
    col for col in metric_columns
    if col in classification_data.columns
]

if not classification_data.empty and available_metrics:

    classification_chart_data = classification_data.melt(
        id_vars=["model"],
        value_vars=available_metrics,
        var_name="Metric",
        value_name="Score"
    )

    fig = px.bar(
        classification_chart_data,
        x="model",
        y="Score",
        color="Metric",
        barmode="group",
        title="Classification Models – Performance Metrics",
        color_discrete_sequence=[
            "#B88746",
            "#879078",
            "#A86F68",
            "#593B32",
            "#D8B98A"
        ]
    )

    fig.update_layout(
        plot_bgcolor="#FFFFFF",
        paper_bgcolor="#F5EFE6",
        font_color="#593B32",
        xaxis_title="Classification Model",
        yaxis_title="Performance Score",
        yaxis=dict(range=[0, 1]),
        legend_title="Evaluation Metric"
    )

    st.plotly_chart(
        fig,
        use_container_width=True,
        key="classification_metrics_comparison"
    )

else:
    st.warning("No recognized classification metrics were found.")






# Confusion Matrix

st.header("Confusion Matrix")

confusion_file = REPORTS_DIR / "classification_confusion_matrices.json"

if confusion_file.exists():

    with open(confusion_file, "r", encoding="utf-8") as file:
        confusion_data = json.load(file)

    selected_model = st.selectbox(
        "Select Classification Model",
        list(confusion_data.keys()),
        index=list(confusion_data.keys()).index("LogisticRegression")
        if "LogisticRegression" in confusion_data else 0,
        key="confusion_model_selector"
    )

    matrix = confusion_data[selected_model]

    matrix_values = [
        [matrix[0][0], matrix[0][1]],
        [matrix[1][0], matrix[1][1]]
    ]

    fig = px.imshow(
        matrix_values,
        color_continuous_scale=[
            "#F5EFE6",
            "#D8B98A",
            "#B88746",
            "#593B32"
        ],
        x=["Predicted 0", "Predicted 1"],
        y=["Actual 0", "Actual 1"],
        title=f"{selected_model} – Confusion Matrix",
        labels={
            "x": "Predicted Class",
            "y": "Actual Class",
            "color": "Number of Cases"
        }
    )

    cell_labels = [["TN", "FP"], ["FN", "TP"]]

    for row in range(2):
        for col in range(2):
            fig.add_annotation(
                x=col,
                y=row,
                text=f"{cell_labels[row][col]}: {matrix_values[row][col]}",
                showarrow=False,
                font=dict(size=16, color="#FFFFFF")
            )

    fig.update_layout(
        plot_bgcolor="#FFFFFF",
        paper_bgcolor="#F5EFE6",
        font_color="#593B32"
    )

    st.plotly_chart(
        fig,
        use_container_width=True,
        key="confusion_matrix_unique_chart"
    )

else:
    st.error("Confusion matrix report was not found.")

# Feature Importance Analysis

st.markdown("---")

st.header("Feature Importance Analysis")

importance_file = REPORTS_DIR / "classification_feature_importance.csv"

if importance_file.exists():

    importance_data = pd.read_csv(importance_file)

    selected_importance_model = st.selectbox(
        "Select Model for Feature Importance",
        importance_data["model"].unique(),
        index=list(importance_data["model"].unique()).index("LogisticRegression") if "LogisticRegression" in importance_data["model"].unique() else 0,
        key="feature_importance_model_selector"
    )

    model_importance = (
        importance_data[
            importance_data["model"] == selected_importance_model
        ]
        .sort_values("importance_mean", ascending=False)
        .head(10)
        .sort_values("importance_mean")
    )

    
    
    fig = go.Figure()

    for _, row in model_importance.iterrows():

        fig.add_trace(
            go.Scatter(
                x=[0, row["importance_mean"]],
                y=[row["feature"], row["feature"]],
                mode="lines",
                line=dict(color="#D8B98A", width=3),
                showlegend=False,
                hoverinfo="skip"
            )
        )

    fig.add_trace(
        go.Scatter(
            x=model_importance["importance_mean"],
            y=model_importance["feature"],
            mode="markers",
            marker=dict(
                size=13,
                color="#B88746",
                line=dict(color="#593B32", width=1)
            ),
            error_x=dict(
                type="data",
                array=model_importance["importance_std"],
                visible=True,
                color="#593B32",
                thickness=1.5,
                width=4
            ),
            name="Feature Importance",
            hovertemplate=(
                "<b>%{y}</b><br>"
                "Mean Importance: %{x:.4f}"
                "<extra></extra>"
            )
        )
    )


    fig.update_layout(
        title=f"Top 10 Important Features – {selected_importance_model}",
        plot_bgcolor="#FFFFFF",
        paper_bgcolor="#F5EFE6",
        font_color="#593B32",
        xaxis_title="Mean Feature Importance",
        yaxis_title="",
        showlegend=False,
        margin=dict(l=20, r=30, t=60, b=40)
    )

    fig.update_xaxes(showgrid=True, gridcolor="#E8D8C3")
    fig.update_yaxes(showgrid=False)

    st.plotly_chart(
        fig,
        use_container_width=True,
        key="classification_feature_importance_chart"
    )


else:
    st.error("Feature importance report was not found.")


# Customer Segmentation Analysis

st.markdown("---")

st.header("Customer Segmentation Analysis")

cluster_file = REPORTS_DIR / "customer_cluster_profile.csv"

if cluster_file.exists():

    cluster_data = pd.read_csv(cluster_file)

    st.subheader("Customer Distribution by Segment")

    fig = px.pie(
        cluster_data,
        names="cluster_name",
        values="customers",
        hole=0.55,
        color="cluster_name",
        color_discrete_map={
            "Regular / Moderate-value Active": "#B88746",
            "High-value Frequent Active": "#879078",
            "Long-lapsed / Low-frequency": "#A86F68"
        },
        title="Customer Distribution Across RFM Segments"
    )

    fig.update_traces(
        textposition="inside",
        textinfo="percent+label",
        hovertemplate=(
            "<b>%{label}</b><br>"
            "Customers: %{value:,}<br>"
            "Share: %{percent}"
            "<extra></extra>"
        )
    )

    fig.update_layout(
        paper_bgcolor="#F5EFE6",
        plot_bgcolor="#FFFFFF",
        font_color="#593B32",
        showlegend=False
    )

    st.plotly_chart(
        fig,
        use_container_width=True,
        key="customer_segment_distribution"
    )


    st.subheader("RFM Segment Comparison")

    rfm_comparison = cluster_data[
        [
            "cluster_name",
            "recency_median",
            "frequency_median",
            "monetary_median"
        ]
    ].melt(
        id_vars="cluster_name",
        var_name="Metric",
        value_name="Value"
    )

    metric_labels = {
        "recency_median": "Recency (Days)",
        "frequency_median": "Frequency (Invoices)",
        "monetary_median": "Monetary (£)"
    }

    rfm_comparison["Metric"] = rfm_comparison["Metric"].map(
        metric_labels
    )

    fig = px.bar(
        rfm_comparison,
        x="cluster_name",
        y="Value",
        color="cluster_name",
        facet_col="Metric",
        facet_col_spacing=0.08,
        color_discrete_map={
            "Regular / Moderate-value Active": "#B88746",
            "High-value Frequent Active": "#879078",
            "Long-lapsed / Low-frequency": "#A86F68"
        },
        title="Median RFM Metrics Across Customer Segments"
    )

    fig.update_layout(
        paper_bgcolor="#F5EFE6",
        plot_bgcolor="#FFFFFF",
        font_color="#593B32",
        showlegend=False
    )

    fig.update_xaxes(
        title="",
        tickangle=-25
    )

    fig.update_yaxes(
        title="Median Value",
        showgrid=True,
        gridcolor="#E8D8C3"
    )
    fig.update_yaxes(matches=None)

    st.plotly_chart(
        fig,
        use_container_width=True,
        key="rfm_segment_comparison"
    )


else:
    st.error("Customer cluster profile report was not found.")

# Clustering Evaluation Metrics

st.markdown("---")

st.subheader("Clustering Evaluation Metrics")

evaluation_file = REPORTS_DIR / "rfm_final_evaluation.csv"

if evaluation_file.exists():

    evaluation_data = pd.read_csv(evaluation_file)

    evaluation_metrics = dict(
        zip(
            evaluation_data["metric"],
            evaluation_data["value"]
        )
    )

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Validation Silhouette",
        f"{float(evaluation_metrics['Validation silhouette']):.3f}"
    )

    col2.metric(
        "Davies-Bouldin Index",
        f"{float(evaluation_metrics['Davies-Bouldin']):.3f}"
    )

    col3.metric(
        "Calinski-Harabasz Index",
        f"{float(evaluation_metrics['Calinski-Harabasz']):,.1f}"
    )

    col4, col5, col6 = st.columns(3)

    col4.metric(
        "Bulk Sensitivity ARI",
        f"{float(evaluation_metrics['Bulk sensitivity overall ARI']):.4f}"
    )

    col5.metric(
        "Standard vs Robust ARI",
        f"{float(evaluation_metrics['Standard vs Robust ARI']):.4f}"
    )

    col6.metric(
        "Label Mismatches",
        str(int(float(evaluation_metrics["Mismatches"])))
    )

else:
    st.error("RFM evaluation report was not found.")


# Selected Clustering Model Evidence

st.markdown("---")

st.subheader("Selected Clustering Model Evidence")

evidence_file = REPORTS_DIR / "selected_model_evidence.csv"

if evidence_file.exists():

    evidence_data = pd.read_csv(evidence_file)

    st.dataframe(
        evidence_data,
        use_container_width=True,
        hide_index=True
    )

else:
    st.error("Selected model evidence report was not found.")


# Association Rules Analysis

st.markdown("---")

st.header("Association Rules Analysis")

association_file = REPORTS_DIR / "association_final_evaluation.csv"

if association_file.exists():

    association_data = pd.read_csv(association_file)

    association_metrics = dict(
        zip(
            association_data["metric"],
            association_data["value"]
        )
    )

    st.subheader("Association Rules Overview")

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Pairwise Strict Rules",
        f"{int(association_metrics['Pairwise strict stable rules at 1%']):,}"
    )

    col2.metric(
        "Pairwise Strong Rules",
        f"{int(association_metrics['Pairwise strong stable rules at 1%']):,}"
    )

    col3.metric(
        "Unique Strong Pairs",
        f"{int(association_metrics['Unique pairs among strong pairwise rules']):,}"
    )

    col4, col5, col6 = st.columns(3)

    col4.metric(
        "Three-item Strict Rules",
        f"{int(association_metrics['Three-item strict stable rules at 1%']):,}"
    )

    col5.metric(
        "Three-item Strong Rules",
        f"{int(association_metrics['Three-item strong stable rules at 1%']):,}"
    )

    col6.metric(
        "Strong 2-to-1 Rules",
        f"{int(association_metrics['Stable strong 2-to-1 rules']):,}"
    )

    st.subheader("Association Rules by Type")

    rule_comparison = pd.DataFrame({
        "Rule Type": [
            "Pairwise Strict",
            "Pairwise Strong",
            "Three-item Strict",
            "Three-item Strong",
            "Strong 2-to-1",
            "Strong 1-to-2"
        ],
        "Number of Rules": [
            association_metrics["Pairwise strict stable rules at 1%"],
            association_metrics["Pairwise strong stable rules at 1%"],
            association_metrics["Three-item strict stable rules at 1%"],
            association_metrics["Three-item strong stable rules at 1%"],
            association_metrics["Stable strong 2-to-1 rules"],
            association_metrics["Stable strong 1-to-2 rules"]
        ],
        "Rule Category": [
            "Pairwise",
            "Pairwise",
            "Three-item",
            "Three-item",
            "Multi-product",
            "Multi-product"
        ]
    })

    fig = px.bar(
        rule_comparison,
        x="Rule Type",
        y="Number of Rules",
        color="Rule Category",
        text="Number of Rules",
        color_discrete_map={
            "Pairwise": "#B88746",
            "Three-item": "#879078",
            "Multi-product": "#A86F68"
        },
        title="Stable Association Rules by Type"
    )

    fig.update_traces(
        textposition="outside",
        hovertemplate=(
            "<b>%{x}</b><br>"
            "Rules: %{y:,.0f}"
            "<extra></extra>"
        )
    )

    fig.update_layout(
        paper_bgcolor="#F5EFE6",
        plot_bgcolor="#FFFFFF",
        font_color="#593B32",
        xaxis_title="Association Rule Type",
        yaxis_title="Number of Rules",
        showlegend=True
    )

    fig.update_xaxes(showgrid=False)
    fig.update_yaxes(showgrid=True, gridcolor="#E8D8C3")

    st.plotly_chart(
        fig,
        use_container_width=True,
        key="association_rules_comparison"
    )

    st.markdown("---")

    st.subheader("Top 10 Strong Association Rules")

    strong_rules_file = REPORTS_DIR / "association_pairwise_strong_rules.csv"
    stable_rules = pd.DataFrame()

    if strong_rules_file.exists():

        strong_rules = pd.read_csv(strong_rules_file)

        stable_rules = strong_rules[
            (strong_rules["population"] == "primary_all") &
           (strong_rules["passes_same_threshold_all_four"] == True)
        ].copy()

        top_rules = stable_rules.sort_values(
            "lift",
            ascending=False
        ).head(10)

        display_rules = top_rules[
            [
                "readable_rule",
                "support_count",
                "confidence",
                "lift"
            ]
        ].copy()

        display_rules["confidence"] = (
            display_rules["confidence"] * 100
        ).round(2)

        display_rules["lift"] = display_rules["lift"].round(2)

        display_rules = display_rules.rename(
            columns={
                "readable_rule": "Association Rule",
                "support_count": "Support Count",
                "confidence": "Confidence (%)",
                "lift": "Lift"
            }
        )

        st.dataframe(
            display_rules,
            use_container_width=True,
            hide_index=True
        )

    else:
        st.error("Strong association rules report was not found.")
    st.subheader("Confidence vs Lift Analysis")

    if not stable_rules.empty:

        fig = px.scatter(
            stable_rules,
            x="confidence",
            y="lift",
            size="support_count",
            color="antecedent_category",
            hover_name="readable_rule",
            hover_data={
                "confidence": ":.2%",
                "lift": ":.2f",
                "support_count": True
            },
            title="Association Rules – Confidence and Lift",
            labels={
                "confidence": "Confidence",
                "lift": "Lift",
                "support_count": "Support Count",
                "antecedent_category": "Product Category"
            },
            color_discrete_sequence=[
                "#B88746",
                "#879078",
                "#A86F68",
                "#593B32"
            ]
        )

        fig.update_layout(
            paper_bgcolor="#F5EFE6",
            plot_bgcolor="#FFFFFF",
            font_color="#593B32"
        )

        fig.update_xaxes(
            tickformat=".0%",
            showgrid=True,
            gridcolor="#E8D8C3"
        )

        fig.update_yaxes(
            showgrid=True,
            gridcolor="#E8D8C3"
        )

        fig.add_hline(
            y=5,
            line_dash="dash",
            line_color="#A86F68",
            line_width=2,
            annotation_text="Lift = 5",
            annotation_position="top left"
    )

        fig.add_vline(
            x=0.70,
            line_dash="dash",
            line_color="#879078",
            line_width=2,
            annotation_text="Confidence = 70%",
            annotation_position="top right"
        )

        st.plotly_chart(
            fig,
            use_container_width=True,
            key="association_confidence_lift"
        )

        st.caption(
    "Strong-rule thresholds: Confidence >= 70% and Lift > 5. "
    "All displayed rules also satisfy the required support and stability criteria."
)

    else:
        st.warning("No stable pairwise association rules are available.")
    

    
  
   
    st.markdown("---")

    st.subheader("Top 10 Strong Three-Item Association Rules")

    three_item_file = REPORTS_DIR / "association_three_item_strong_rules.csv"
    stable_three_item = pd.DataFrame(
    columns=[
        "population",
        "passes_same_threshold_all_four",
        "lift",
        "three_product_description",
        "support_count",
        "confidence",
        "rule_type",
        "antecedent_description",
        "consequent_description"
    ]
)

    if three_item_file.exists():

        three_item_data = pd.read_csv(three_item_file)

        stable_three_item = three_item_data[
            (three_item_data["population"] == "primary_all") &
            (three_item_data["passes_same_threshold_all_four"] == True)
        ].copy()

        top_three_item = (
            stable_three_item
            .sort_values("lift", ascending=False)
            .head(10)
            .copy()
        )

        if not top_three_item.empty:

            # Top 10 Rules Table
            display_three_item = top_three_item[
                [
                    "three_product_description",
                    "support_count",
                    "confidence",
                    "lift"
                ]
            ].copy()

            display_three_item["confidence"] = (
                display_three_item["confidence"] * 100
            ).round(2)

            display_three_item["lift"] = (
                display_three_item["lift"].round(2)
            )

            display_three_item = display_three_item.rename(
                columns={
                    "three_product_description": "Three-Product Association",
                    "support_count": "Support Count",
                    "confidence": "Confidence (%)",
                    "lift": "Lift"
                }
            )

            st.dataframe(
                display_three_item,
                use_container_width=True,
                hide_index=True
            )

            # Top 10 Rules Bar Chart
            st.markdown("---")

            st.subheader("Top 10 Three-Item Rules by Lift")

          
            chart_data = top_three_item.sort_values(
                "lift",
                ascending=True
            ).copy()

            chart_data["Rule Label"] = [
                f"Rule {i}"
                for i in range(1, len(chart_data) + 1)
            ]

            fig = px.bar(
                chart_data,
                x="lift",
                y="Rule Label",
                orientation="h",
                text="lift",
                color_discrete_sequence=["#B88746"],
                custom_data=["three_product_description", "support_count", "confidence"],
                title="Top 10 Three-Item Association Rules"
            )

            fig.update_traces(
                texttemplate="%{x:.2f}",
                textposition="outside",
                cliponaxis=False,
                marker_line_color="#593B32",
                marker_line_width=0.5,
                hovertemplate=(
                    "<b>%{customdata[0]}</b><br>"
                    "Support Count: %{customdata[1]}<br>"
                    "Confidence: %{customdata[2]:.2%}<br>"
                    "Lift: %{x:.2f}"
                    "<extra></extra>"
                )
            )

            fig.update_layout(
                paper_bgcolor="#F5EFE6",
                plot_bgcolor="#FFFFFF",
                font_color="#593B32",
                showlegend=False,
                height=480,
                margin=dict(l=30, r=70, t=65, b=45),
                xaxis_title="Lift",
                yaxis_title="Association Rule"
            )

            fig.update_xaxes(
                showgrid=True,
                gridcolor="#E8D8C3",
                rangemode="tozero"
            )

            fig.update_yaxes(
                showgrid=False,
                autorange="reversed"
            )

            st.plotly_chart(
                fig,
                use_container_width=True,
                key="three_item_lift_bar_chart"
            )


        else:
            st.warning("No stable three-item rules were found.")

    else:
        st.error("Three-item association rules report was not found.")

    st.markdown("---")

    st.subheader("Top 10 Strong 2-to-1 Association Rules")

    two_to_one_rules = stable_three_item[
        stable_three_item["rule_type"] == "2_to_1"
    ].copy()

    top_two_to_one = two_to_one_rules.sort_values(
        "lift",
        ascending=False
    ).head(10)

    if not top_two_to_one.empty:

        display_two_to_one = top_two_to_one[
            [
                "antecedent_description",
                "consequent_description",
                "support_count",
                "confidence",
                "lift"
            ]
        ].copy()

        display_two_to_one["confidence"] = (
            display_two_to_one["confidence"] * 100
        ).round(2)

        display_two_to_one["lift"] = (
            display_two_to_one["lift"].round(2)
        )

        display_two_to_one = display_two_to_one.rename(
            columns={
                "antecedent_description": "Products Purchased Together",
                "consequent_description": "Associated Product",
                "support_count": "Support Count",
                "confidence": "Confidence (%)",
                "lift": "Lift"
            }
        )

        st.dataframe(
            display_two_to_one,
            use_container_width=True,
            hide_index=True
        )

    else:
        st.warning("No stable 2-to-1 association rules were found.")

    st.subheader("Top 10 2-to-1 Rules by Lift")

    if not top_two_to_one.empty:

        chart_two_to_one = top_two_to_one.sort_values(
            "lift",
            ascending=True
        ).copy()

        chart_two_to_one["Rule Label"] = [
            f"Rule {i}"
            for i in range(1, len(chart_two_to_one) + 1)
        ]

        fig = px.bar(
            chart_two_to_one,
            x="lift",
            y="Rule Label",
            orientation="h",
            text="lift",
            color_discrete_sequence=["#879078"],
            custom_data=[
                "antecedent_description",
                "consequent_description",
                "support_count",
                "confidence"
            ],
            title="Top 10 Strong 2-to-1 Association Rules"
        )

        fig.update_traces(
            texttemplate="%{x:.2f}",
            textposition="outside",
            cliponaxis=False,
            hovertemplate=(
                "<b>Products Purchased Together:</b><br>"
                "%{customdata[0]}<br><br>"
                "<b>Associated Product:</b><br>"
                "%{customdata[1]}<br><br>"
                "Support Count: %{customdata[2]}<br>"
                "Confidence: %{customdata[3]:.2%}<br>"
                "Lift: %{x:.2f}"
                "<extra></extra>"
            )
        )

        fig.update_layout(
            paper_bgcolor="#F5EFE6",
            plot_bgcolor="#FFFFFF",
            font_color="#593B32",
            showlegend=False,
            height=480,
            margin=dict(l=30, r=70, t=65, b=45),
            xaxis_title="Lift",
            yaxis_title="Association Rule"
        )

        fig.update_xaxes(
            showgrid=True,
            gridcolor="#E8D8C3",
            rangemode="tozero"
        )

        fig.update_yaxes(
            showgrid=False,
            autorange="reversed"
        )

        st.plotly_chart(
            fig,
            use_container_width=True,
            key="two_to_one_lift_chart"
        )

    else:
        st.warning("No stable 2-to-1 rules are available for the chart.")

    st.markdown("---")

    st.subheader("Strong 1-to-2 Association Rules")

    one_to_two_rules = stable_three_item[
        stable_three_item["rule_type"] == "1_to_2"
    ].copy()

    if not one_to_two_rules.empty:

        display_one_to_two = one_to_two_rules[
            [
                "antecedent_description",
                "consequent_description",
                "support_count",
                "confidence",
                "lift"
            ]
        ].copy()

        display_one_to_two["confidence"] = (
            display_one_to_two["confidence"] * 100
        ).round(2)

        display_one_to_two["lift"] = (
            display_one_to_two["lift"].round(2)
        )

        display_one_to_two = display_one_to_two.rename(
            columns={
                "antecedent_description": "Associated Product",
                "consequent_description": "Products Purchased Together",
                "support_count": "Support Count",
                "confidence": "Confidence (%)",
                "lift": "Lift"
            }
        )

        st.dataframe(
            display_one_to_two,
            use_container_width=True,
            hide_index=True
        )

    else:
        st.warning("No stable 1-to-2 association rules were found.")

    st.markdown("---")
    st.subheader("Association Rules - Key Findings")

    evaluation_data = pd.read_csv(
        REPORTS_DIR / "association_final_evaluation.csv"
    )

    metrics = evaluation_data.set_index("metric")["value"]

    summary_items = [
        ("Pairwise Strict Rules", "Pairwise strict stable rules at 1%"),
        ("Pairwise Strong Rules", "Pairwise strong stable rules at 1%"),
        ("Unique Product Pairs", "Unique pairs among strong pairwise rules"),
        ("Three-Item Strict Rules", "Three-item strict stable rules at 1%"),
        ("Three-Item Strong Rules", "Three-item strong stable rules at 1%"),
        ("Strong 2-to-1 Rules", "Stable strong 2-to-1 rules"),
    ]

    for start in range(0, len(summary_items), 3):
        cols = st.columns(3)

        for col, (label, metric_name) in zip(
            cols, summary_items[start:start + 3]
        ):
            value = metrics[metric_name]
            col.metric(label, f"{value:,.0f}")

    
    st.markdown("#### Conditional Pair Enrichment")

    enrichment = metrics["Median conditional pair enrichment"]
    mean_enrichment = metrics["Mean conditional pair enrichment"]
    high_enrichment = metrics[
       "Strong stable 1-to-2 rules with enrichment >= 1.5"
    ]

    col1, col2, col3 = st.columns(3)

    col1.metric("Median Enrichment", f"{enrichment:.2f}")
    col2.metric("Mean Enrichment", f"{mean_enrichment:.2f}")
    col3.metric("Rules with Enrichment >= 1.5", f"{high_enrichment:.0f}")

    st.info(
        "Association rules identify product co-occurrence patterns, "
        "not causal relationships. The conditional pair enrichment "
        "results indicate limited additional joint-enrichment evidence."
    )





else:
    st.error("Association rules evaluation report was not found.")
