from setuptools import setup, find_packages

with open("requirements.txt") as f:
    install_requires = [
        line.strip() for line in f.read().strip().split("\n")
        if line.strip() and not line.strip().startswith("#")
    ]

with open("README.md") as f:
    long_description = f.read()

setup(
    name="credit_control",
    version="1.0.0",
    description="Production-grade receivable-ageing-based credit control for ERPNext & POS Awesome",
    long_description=long_description,
    long_description_content_type="text/markdown",
    author="Credit Control Team",
    packages=find_packages(),
    zip_safe=False,
    include_package_data=True,
    install_requires=install_requires,
    python_requires=">=3.10",
)
