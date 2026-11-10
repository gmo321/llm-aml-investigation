
# Part II
## Experiment I

**[2pts]** What is the dependent variable (ie. what you would like to influence by changing an independent variable)? If it is not validation reward, why is it important?

The dependent variable was each run's peak validation reward (reward/reward_mean_val) over eight training epochs.

**[2pts]** What is the independent variable (ie. one you can manipulate), and  what settings of it will you consider? Why would different settings of the independent variable plausibly be related to the dependent variable?

The independent variable is the learning rate (--lr). We tested six values: 3e-6, 1e-5, 3e-5, 1e-4, 3e-4, and 1e-3. The learning rate controls the size of model updates. Smaller values may lead to slow improvement within eight epochs, while larger values may make training unstable.

**[1pt]** Are there any nuisance variables (ie. ones that could introduce noise to results)? If so, are you going to control for them? Why or why not?

We held the training budget at 8 epochs, the prompt and completion batch sizes at 8 and 4, the number of completions per prompt at 4, the generation limit at 32 tokens, and the KL weight at 0.04. We used `seed=0` for all six runs. These controls reduce variation from training budget, sampling, and regularization. We used one seed, so the ranking may vary across seeds.

**[1pt]** Documentation—how can you identify **(a)** runs associated to the experiment later, **(b)** each of their precise configurations (a set of variables such that results are deterministic given them—ie. hyperparameters, code, random seed(s), etc.), and **(c)** the results that each achieved?

(a) Filter the [Comet Experiments page](https://www.comet.com/wow-cmpt983/wow-assignment2/view/new/experiments) by `Exp1-LR`. Match the run name suffixes below to the corresponding rows in `wow_comet_run_data.csv`.

(b) The shared settings and seed are listed above. Each run's Hyperparameters and Code tabs are the references for its full configuration and training code. The exported CSV contains no Git commit for these six runs.

(c) The results table reports the `reward/reward_mean_val (Max)` column from `wow_comet_run_data.csv`.

**[2pts]** Summarize the results, and draw conclusions relating the independent and dependent variables. Optionally, note down any next steps or useful things you observed.

| Learning rate | Run suffix | Peak validation reward |
|---|---|---:|
| `3e-6` | `02edc70b` | -0.366796 |
| `1e-5` | `c4d33706` | -0.016540 |
| `3e-5` | `6a6e7748` | -0.082463 |
| `1e-4` | `7adb2435` | **0.116548** |
| `3e-4` | `fe3c2d13` | 0.074706 |
| `1e-3` | `92d0fb32` | -0.007396 |

1e-4 achieved the highest peak validation reward. Both larger learning rates scored lower, so increasing the learning rate beyond 1e-4 did not improve the peak reward among the settings tested within eight epochs. Based on this result, we fixed the learning rate at 1e-4 in Experiment II and in our best model.

## Experiment II

**[2pts]** What is the dependent variable (ie. what you would like to influence by changing an independent variable)? If it is not validation reward, why is it important?

The main dependent variable is the validation reward. We use the highest reward/reward_mean_val across all evaluated epochs in each run. This is also the metric used to grade Part III.
We also look at the KL loss (kl_loss/kl_loss). It helps us understand how much the trained model changes from the original model and why different KL weights may lead to different rewards.

**[2pts]** What is the independent variable (ie. one you can manipulate), and  what settings of it will you consider? Why would different settings of the independent variable plausibly be related to the dependent variable?

The independent variable is grpo_kl_weight. 
We test four values: 0, 0.01, 0.04, and 0.16.
It controls the strength of the KL penalty in the GRPO loss: Loss = -RL objective + KL weight × KL loss. It keeps the trained model close to the original model. If the KL weight is too high, the model may not change enough to learn better rewrites. If the KL weight is too low, the model may focus too much on the reward. This could lead to unnatural text or unstable training.

**[1pt]** Are there any nuisance variables (ie. ones that could introduce noise to results)? If so, are you going to control for them? Why or why not?

We identify several factors that could affect the results.
- Learning rate: We first keep it at 1e-4, which was the best value in Experiment I. We also test the two extreme KL weights (0 and 0.16) with learning rates of 3e-5 and 3e-4. This helps us check whether our results depend on the learning rate.
- Random seed: We fix the seed at 0 for all runs. Repeating the same settings gave the same result: KL 0.04 with learning rate 1e-4 gave 0.116548 in both Experiment I and Experiment II. Due to limited computing resources, we do not test other seeds.
- Training length: To save computing time, we use 8 epochs for the main experiments, instead of the full 32 epochs epochs. Later, we run the two best KL settings for the full 32 epochs.
- Other settings: We keep the other settings unchanged: SmolLM2-135M-Instruct, bs=8, grpo_completions=4, grpo_max_new_tokens=32, grpo_clip=0.05, and grpo_grad_steps=2. We use --num_workers 2 instead of the default 4 because 4 workers caused Colab's 2-CPU runtime to freeze. This change only affects data loading, not model training. 

**[1pt]** Documentation—how can you identify **(a)** runs associated to the experiment later, **(b)** each of their precise configurations (a set of variables such that results are deterministic given them—ie. hyperparameters, code, random seed(s), etc.), and **(c)** the results that each achieved?

(a) All runs are saved in the Comet project wow-cmpt983/wow-assignment2. The main experiment runs use the tag Exp2-KL. Because Comet's free plan does not allow project sharing, we also export the results to comet_runs.csv inside CometEvidence.zip. 
(b) Comet records the hyperparameters for each run. The code was uploaded to Github.
(c) The results table reports the reward/reward_mean_val (Max) column from wow_comet_run_data.csv. We use the highest value from each run. Main experiment results:
| KL weight | lr | Run suffix | Peak validation reward |
|---|---|---|---|
| 0 | 1e-4 | c35f86be | 0.319468 |
| 0.01 | 1e-4 | 60d61fb2 | 0.249930 |
| 0.04 | 1e-4 | 5e6e9792 | 0.116548 |
| 0.16 | 1e-4 | 45595136 | -0.169492 |
| 0 | 3e-5 | 8025393e | 0.066743 |
| 0.16 | 3e-5 | f9bff91b | -0.284682 |
| 0 | 3e-4 | b899d848 | 0.034140 |
| 0.16 | 3e-4 | 16fd9a97 | -0.040149 |

**[2pts]** Summarize the results, and draw conclusions relating the independent and dependent variables. Optionally, note down any next steps or useful things you observed.

Lower KL weight gave higher validation reward. At lr 1e-4, the best validation reward dropped steadily as the KL weight increased: 0.319 (KL 0), 0.250 (0.01), 0.117 (0.04) and −0.169 (0.16). This was different from that a middle value maybe best. The KL loss confirmed the leash effect: a smaller weight let the model move further from the reference model (0.140 at KL 0 vs. 0.060 at KL 0.16), and in this task that helped. The generated samples at KL 0 were still fluent and on-topic, so we saw no obvious reward hacking.
The result did not depend on the learning rate we fixed: KL 0 beat KL 0.16 at lr 3e-5, 1e-4 and 3e-4. Based on this, we used KL weight 0 for our best model. Since we used one seed and only 58 validation examples (about ±0.13 noise), a useful next step would be repeating the runs with several seeds.

# Best Model

**[4pts]** For the most performant model, document its complete hyperparameter setting and identify the existing hyperparameters you tuned. Algorithmic changes are not permitted in parts II or III. Include the link to your best Comet run, the epoch number with its highest logged `reward/reward_mean_val`, and that validation reward value. This is the epoch used for Part III grading.

### Best run and evidence
- **Comet run name:** `grpo-bs8-epochs32-grpo_completions16-grpo_max_new_tokens32-lr1.00e-04-3c710031`
- **Run ID (suffix):** `3c710031`
- **Comet link:** https://www.comet.com/wow-cmpt983/wow-assignment2/a091c6e32b4542169cfd2a67734041d1?experiment-tab=metrics&viewId=new
- **Workspace/project link:** https://www.comet.com/wow-cmpt983/wow-assignment2/view/new/experiments
- **Comet tag:** `Best`
- **Best epoch (highest logged `reward/reward_mean_val`):** **epoch 19**
- **`reward/reward_mean_val` at epoch 19:** **1.687** (1.687322 in the CSV export)
- **For comparison:** the final epoch (32) reached about 1.35, so the best epoch is earlier than the last one. Part III uses the epoch-19 value.
- **Code version:** Git tag `submitted_code`, commit `3354ea3`, repo link: https://github.com/sibeizhou/Wow.git
- **Evidence files in CometEvidence.zip:** `wow_comet_run_data.csv` (all runs), `best_run_hyperparameters_1.png`, `best_run_hyperparameters_2.png`, `best_run_reward_per_epoch_chart` (per-epoch validation reward chart showing the peak at epoch 19)

### Complete hyperparameter setting
Model: `HuggingFaceTB/SmolLM2-135M-Instruct`. 
Data: default train and validation files (`headline2sentiment_ex32_s0_train.json` / `..._val.json`).

| Hyperparameter | Value |
|---|---|
| `lr` | 1e-4 |
| `epochs` | 32 |
| `epochs_warmup` | 4 |
| `bs` | 8 |
| `cbs` | 16 (equals `grpo_completions`) |
| `grpo_completions` | 16 |
| `grpo_max_new_tokens` | 32 |
| `grpo_kl_weight` | 0 |
| `grpo_clip` | 0.05 |
| `grpo_grad_steps` | 2 |
| `eval_iter` | 1 |
| `num_workers` | 2 |
| `persistent_workers` | true |
| `hw_mp_ctx` | fork |
| `gpus` | [0] |
| `save_iter` | 0 |
| `resume` | null |
| `wd`, `beta1`, `beta2` | 1e-4, 0.95, 0.999 |
| `seed` | 0 |
| `autocast`, `speedup` | True, gpu |

Command (reconstructed from the logged hyperparameters; all other arguments at defaults):
`python TrainGRPO.py --lr 1e-4 --grpo_completions 16 --grpo_kl_weight 0 --eval_iter 1 --num_workers 2 --comet online --comet_workspace wow-cmpt983 --comet_project wow-assignment2`

Run duration was about 40 minutes (2374 s) on a Colab GPU.

### Hyperparameters tuned
Compared with the defaults in `get_args()` of `TrainGRPO.py`, three hyperparameters
were changed in the best run:

| Hyperparameter | Default | Best run |
|---|---|---|
| `lr` | 0 (learning disabled) | 1e-4 |
| `grpo_completions` | 4 | 16 |
| `grpo_kl_weight` | 0.04 | 0 |

All other hyperparameters (`epochs`, `epochs_warmup`, `bs`, `grpo_max_new_tokens`, `grpo_clip`, `grpo_grad_steps`, optimizer settings) are at their default values. `cbs` is derived from `grpo_completions` by the script, and `eval_iter` / `num_workers` are evaluation and hardware settings, not tuned for performance.
No algorithmic changes were made: the training algorithm, reward function and evaluation procedure are unchanged, and the validation data is the required default.

- **Why we chose lr = 1e-4:** In the `Exp1-LR` sweep (6 runs, lr 3e-6 to 1e-3, other settings fixed), lr 1e-4 had the highest max validation reward (0.117, run 7adb2435). Longer runs with more completions confirmed that 1e-4 and 5e-5 both work (1.68 at 32 completions). 
Note: the Exp1-LR sweep used 4 completions, 8 epochs, and kl=0.04, where all rewards stayed near zero, so it is only indicative.
- **Why we chose grpo_completions = 16:** 4 completions never exceeded 0.32; 8 reached 1.53; 16 reached 1.687; 32 reached 1.684 but took about twice as long (4502 s vs 2374 s). 
Note: the 4-completion runs were short (8 epochs) while the larger runs used 20-32 epochs, so this comparison also reflects training length, not only the number of completions.
- **Why we chose grpo_kl_weight = 0:** In the `Exp2-KL` runs (4 completions, 8 epochs), kl=0 beat kl=0.16 at all three learning rates tried, and was best at lr 1e-4 (0.319 at kl=0, 0.250 at kl=0.01, 0.117 at kl=0.04, -0.169 at kl=0.16). At lr 3e-4 all rewards were near zero (0.034 at kl=0 vs 0.075 at kl=0.04; the kl=0.04 run at lr 3e-4 is from the Exp1-LR sweep), so there is no clear ordering there. At 8 completions / 32 epochs, kl=0 also beat kl=0.01 (1.525 vs 1.426). The KL penalty therefore did not help validation reward in our runs.
- Validation reward peaked at epoch 19 and declined afterwards (about 1.69 to 1.35), so the highest-reward epoch is not the final one.
- We ran every configuration with a single seed (seed=0), so we don't know how much results vary across seeds. Differences of about 0.003 (e.g. 1.687 vs 1.684 for completions 16 vs 32) should not be treated as meaningful.
- Comet did not record git metadata for this run as we executed it on Colab. We identified commit `3354ea3` by comparing the code logged in the run's Code tab with our repository history.
