# SpamShield AI Datasets

This directory stores training and evaluation datasets used by the SpamShield AI machine learning pipeline.

## Primary Public Dataset
By default, SpamShield AI attempts to download the **UCI SMS Spam Collection Dataset** (`SMSSpamCollection`, 5,574 real labeled SMS messages: 4,827 ham and 747 spam) from the UCI Machine Learning Repository:

- Source: Almeida, T.A., Gómez Hidalgo, J.M., Yamakami, A. (2011). *Contributions to the Study of SMS Spam Filtering: New Collection and Results*. ACM DocEng 2011.
- URL: https://archive.ics.uci.edu/dataset/228/sms+spam+collection

When downloaded, it is cached locally as `dataset/sms_spam_collection.csv` (ignored by Git via `.gitignore`).

## Demonstration Fallback Dataset
If the environment is offline or the remote archive is unreachable during initial setup, SpamShield AI falls back to a small, clearly labeled demonstration dataset (`dataset/demo_sms_spam.csv`) so the end-to-end pipeline remains testable without fabricating real-dataset evaluation metrics.

## Custom Dataset Retraining
You can upload any CSV dataset via the **Model Intelligence** page in the Streamlit dashboard. Supported column names include:
- Message columns: `message`, `text`, `sms`, `email`, `content`, `body`, `v2`
- Label columns: `label`, `category`, `class`, `target`, `spam`, `is_spam`, `v1`
- Label values: `spam`/`ham`, `1`/`0`, `true`/`false`, `yes`/`no`, `phishing`/`legitimate`
