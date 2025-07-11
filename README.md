# Code samples for Microsoft identity platform documentation - Python

Welcome to the Microsoft Identity Platform Python Code Samples repository!

This repository provides a comprehensive set of end-to-end samples demonstrating how to integrate Microsoft Entra ID authentication and authorization into Python applications. The samples are organized by scenario and technology, making it easy to find the right starting point for your needs.

## 📁 Repository Structure

The samples are grouped by application type and scenario:

| Folder            | App description                                                                                  | Authentication libraries                      |
|-------------------|-------------------------------------------------------------------------------------------------|-----------------------------------------------|
| [flask-web-app](./flask-web-app)      | Multi-purpose Flask web application with Microsoft Entra sign-in, External ID, B2C support | ms-identity-python[flask]<br>MSAL Python        |
| [django-web-app](./django-web-app)    | Multi-purpose Django web application with Microsoft Entra sign-in, External ID, B2C support | ms-identity-python[django]<br>MSAL Python       |
| [console-app-device-code](./console-app-device-code) | Console application using device code flow for user authentication | MSAL Python |
| [cli-access-protected-api](./cli-access-protected-api) | CLI application accessing protected APIs using client credentials | MSAL Python |
| [protect-function-app](./protect-function-app) | Azure Function protected with Easy Auth and scope validation | Azure Functions |
| [daemon-console-app](./daemon-console-app) | Daemon applications using client credentials (secret/certificate) | MSAL Python |
| [on-behalf-of-flow](./on-behalf-of-flow) | Multi-tier application demonstrating On-Behalf-Of (OBO) flow | MSAL Python |

---

Each folder contains one or more samples, each with its own README and instructions.

---

## 🚀 Getting Started

1. Browse the folders above to find the app type/scenario that matches your use case.
2. Read the sample's README.md for prerequisites, setup instructions, and code walkthroughs.
3. Clone and run the sample following the provided steps.

All samples are built with Python 3.8+ and the latest Microsoft Authentication Library (MSAL) for Python.

---

## 📝 Configuration & Security

- Configuration is managed via `.env` files and environment variables.
- Each sample includes multiple `.env.sample` templates for different identity providers (Entra ID, External ID, B2C).
- Secrets and credentials should never be committed to source control. Use environment variables or [Azure Key Vault](https://learn.microsoft.com/azure/key-vault/general/basic-concepts) for sensitive data.

---

## 🤝 Contributing

We welcome contributions!  
Please see [CONTRIBUTING.md](CONTRIBUTING.md) for guidelines on submitting new samples or improvements.

---

## 📢 Support & Feedback

- For questions, open an [issue](https://github.com/Azure-Samples/ms-identity-docs-code-python/issues).
- For Microsoft identity platform documentation, visit [learn.microsoft.com/entra/identity-platform](https://learn.microsoft.com/entra/identity-platform).

---

## 📄 License

This project is licensed under the [MIT License](LICENSE.md).

---

## 📚 Resources

- Documentation on learn.microsoft.com
  - [Microsoft identity platform product documentation](https://learn.microsoft.com/entra/identity-platform/)
  - [Microsoft Authentication Library (MSAL) documentation](https://learn.microsoft.com/entra/identity-platform/msal-overview)
- Authentication library source code on GitHub
  - [Microsoft Authentication Library (MSAL) for Python](https://github.com/AzureAD/microsoft-authentication-library-for-python)
  - [MSAL for Python SDK Docs](https://msal-python.readthedocs.io/en/latest/)
- Python Package Index
  - [msal on PyPI](https://pypi.org/project/msal/)
  - [ms-identity-python on PyPI](https://pypi.org/project/identity/)

---
