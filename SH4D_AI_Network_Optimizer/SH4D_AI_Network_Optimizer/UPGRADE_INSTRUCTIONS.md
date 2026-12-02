# Upgrade your existing project without losing your observations

1. In the old project terminal, press `Ctrl + C` to stop Flask.
2. Make a backup copy of `network_data.db` somewhere safe.
3. Extract `SH4D_AI_Network_Optimizer_Adaptive.zip`.
4. Open the extracted `SH4D_AI_Network_Optimizer` folder. Copy **all its contents** into your existing `SH4D_AI_Network_Optimizer` project folder (the folder that already contains your old `run.bat`).
5. When Windows asks, choose **Replace the files in the destination**. Do not delete or replace `network_data.db`. The new code automatically adds the new database columns and preserves your existing observations.
6. Double-click the existing folder's `run.bat`. Open `http://127.0.0.1:5000`.
7. Click **RETRAIN AI MODEL** once. The old model file uses a different feature format; the new engine will create a compatible model.

If you prefer a separate folder, copy your old `network_data.db` into the newly extracted project folder before running it.
