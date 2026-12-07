"""MMN Milestone 2c - plots from saved metrics/predictions (no retraining). Run: python scripts/04_make_plots.py"""
import pathlib, glob
import numpy as np, pandas as pd
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
ROOT = pathlib.Path(__file__).resolve().parents[1]; R = ROOT/"reports"; F = R/"figures"; F.mkdir(exist_ok=True)
BLUE, DARK, GREY, RED = "#2B6CB0", "#1A365D", "#A0AEC0", "#C05621"
plt.rcParams.update({"font.size":9,"axes.spines.top":False,"axes.spines.right":False,"axes.edgecolor":"#718096",
                     "axes.grid":True,"grid.color":"#E2E8F0","grid.linewidth":.6,"axes.axisbelow":True,"figure.dpi":150})
TASKS = ["Sy_from_Su","Su_from_Sy","A5_from_Su_Sy","Bhn_from_Su","Su_context_only","Sy_context_only"]
UNIT = {"Sy":"MPa","Su":"MPa","A5":"%","Bhn":"HB"}
cv = pd.read_csv(R/"metrics_cv_grouped.csv"); ho = pd.read_csv(R/"metrics_holdout.csv")
lofo = pd.read_csv(R/"metrics_leave_one_family_out.csv"); imp = pd.read_csv(R/"permutation_importance.csv")
def best_of(t): return cv[(cv.task==t)&(cv.model!="Baseline (mean)")].sort_values("RMSE_mean").iloc[0].model
def pred(t):
    return pd.read_csv(next(iter(glob.glob(str(R/f"predictions/{t}_holdout_*.csv")))))
def target(t): return t.split("_")[0]
def title(t, m): return f"{t.replace('_',' ')}  ({m})"

# 1 Actual vs predicted (hold-out)
fig, axs = plt.subplots(2,3, figsize=(12,7.4))
for ax,t in zip(axs.flat,TASKS):
    p=pred(t); m=best_of(t); r2=ho[(ho.task==t)&(ho.model==m)].iloc[0]
    ax.scatter(p.actual,p.predicted,s=14,color=BLUE,alpha=.65,edgecolor="white",linewidth=.4)
    lo,hi=min(p.actual.min(),p.predicted.min()),max(p.actual.max(),p.predicted.max()); ax.plot([lo,hi],[lo,hi],color=GREY,lw=1.2)
    u=UNIT[target(t)]; ax.set_xlabel(f"Actual ({u})"); ax.set_ylabel(f"Predicted ({u})"); ax.set_title(title(t,m),fontsize=9.5,loc="left")
    ax.text(.04,.95,f"R²={r2.R2:.3f}  MAE={r2.MAE:.1f}  RMSE={r2.RMSE:.1f}  n={int(r2.n_test)}",transform=ax.transAxes,va="top",fontsize=8.5,color="#2D3748")
fig.suptitle("Actual vs predicted on the held-out test set (grouped split; grey line = perfect prediction)",x=.01,ha="left",fontsize=11)
fig.tight_layout(); fig.savefig(F/"01_actual_vs_predicted.png"); plt.close(fig)

# 2 Model comparison (grouped CV R2 with SD; dot = hold-out)
fig, axs = plt.subplots(2,3, figsize=(12,7.4), sharex=False)
for ax,t in zip(axs.flat,TASKS):
    c=cv[cv.task==t].reset_index(drop=True); h=ho[ho.task==t].set_index("model")
    y=np.arange(len(c))[::-1]; b=best_of(t)
    cols=[GREY if m=="Baseline (mean)" else (DARK if m==b else BLUE) for m in c.model]
    ax.barh(y,c.R2_mean.clip(lower=-.05),xerr=c.R2_sd,color=cols,height=.6,error_kw=dict(ecolor="#4A5568",lw=1,capsize=2))
    ax.scatter([h.loc[m,"R2"] for m in c.model],y,marker="D",s=22,color=RED,zorder=3)
    ax.set_yticks(y); ax.set_yticklabels(c.model,fontsize=8); ax.set_xlim(-.05,1.18); ax.set_xlabel("R²"); ax.set_title(t.replace("_"," "),fontsize=9.5,loc="left")
    for yy,v in zip(y,c.R2_mean): ax.text(1.03,yy,f"{v:.2f}",va="center",fontsize=8,color="#2D3748")
axs[0,0].scatter([],[],marker="D",s=22,color=RED,label="hold-out test R²"); fig.legend(*axs[0,0].get_legend_handles_labels(),loc="lower center",ncol=1,frameon=False,fontsize=8.5)
fig.suptitle("Model comparison: grouped 5-fold CV R² (bar ± SD; darkest = best by CV RMSE) vs hold-out test (diamond)",x=.01,ha="left",fontsize=11)
fig.tight_layout(rect=(0,.03,1,1)); fig.savefig(F/"02_model_comparison.png"); plt.close(fig)

# 3 Permutation importance
fig, axs = plt.subplots(2,3, figsize=(12,7.4))
for ax,t in zip(axs.flat,TASKS):
    d=imp[imp.task==t].sort_values("rmse_increase_mean"); ax.barh(d.feature,d.rmse_increase_mean,xerr=d.rmse_increase_sd,color=BLUE,height=.6,error_kw=dict(ecolor="#4A5568",lw=1,capsize=2))
    ax.set_xlabel(f"RMSE increase when shuffled ({UNIT[target(t)]})"); ax.set_title(title(t,d.model.iloc[0]),fontsize=9.5,loc="left")
fig.suptitle("Permutation importance on the hold-out set (Family/E/Ro/mu overlap, so Family can look unimportant)",x=.01,ha="left",fontsize=11)
fig.tight_layout(); fig.savefig(F/"03_feature_importance.png"); plt.close(fig)

# 4 Residuals
fig, axs = plt.subplots(2,6, figsize=(16,6.2), gridspec_kw=dict(height_ratios=[3,2]))
for i,t in enumerate(TASKS):
    p=pred(t); u=UNIT[target(t)]
    axs[0,i].scatter(p.predicted,p.residual,s=10,color=BLUE,alpha=.6,edgecolor="white",linewidth=.3); axs[0,i].axhline(0,color=GREY,lw=1.2)
    axs[0,i].set_title(t.replace("_"," "),fontsize=9,loc="left"); axs[0,i].set_xlabel(f"Predicted ({u})",fontsize=8); axs[0,i].set_ylabel(f"Residual ({u})" if i==0 else "",fontsize=8)
    axs[1,i].hist(p.residual,bins=25,color=BLUE,edgecolor="white"); axs[1,i].set_xlabel(f"Residual ({u}); mean={p.residual.mean():.1f}, SD={p.residual.std():.1f}",fontsize=7.5)
fig.suptitle("Residual analysis on the hold-out set (actual − predicted)",x=.01,ha="left",fontsize=11)
fig.tight_layout(); fig.savefig(F/"04_residuals.png"); plt.close(fig)

# 5 Leave-one-family-out heatmap (best CV model per task)
rows=[]
for t in TASKS:
    m=best_of(t); d=lofo[(lofo.task==t)&(lofo.model==m)]
    for _,r in d.iterrows(): rows.append((t,r.held_out_family,r.R2,r.MAE,r.n_test))
L=pd.DataFrame(rows,columns=["task","family","R2","MAE","n"]); P=L.pivot(index="family",columns="task",values="R2")[TASKS]
fig,ax=plt.subplots(figsize=(10,3.9)); v=P.clip(-1,1).values
im=ax.imshow(v,cmap="RdBu",vmin=-1,vmax=1,aspect="auto")
ax.set_xticks(range(len(TASKS))); ax.set_xticklabels([t.replace("_"," ") for t in TASKS],fontsize=8.5,rotation=15,ha="right"); ax.set_yticks(range(len(P))); ax.set_yticklabels(P.index,fontsize=8.5)
for i in range(v.shape[0]):
    for j in range(v.shape[1]):
        x=P.values[i,j]
        if not np.isnan(x): ax.text(j,i,f"{x:.2f}" if x>-10 else "<-10",ha="center",va="center",fontsize=8,color="white" if abs(v[i,j])>.6 else "#1A202C")
ax.grid(False); ax.set_title("Leave-one-family-out R² (family unseen in training)",fontsize=10,loc="left"); ax.set_xlabel("Colour clipped to ±1; blue = useful, red = worse than predicting the mean; blank = no data",fontsize=8)
fig.colorbar(im,ax=ax,fraction=.025); fig.tight_layout(); fig.savefig(F/"05_leave_one_family_out.png"); plt.close(fig)
L.to_csv(R/"lofo_best_model_summary.csv",index=False); print("figures:",sorted(p.name for p in F.glob('*.png')))
