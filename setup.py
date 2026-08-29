from setuptools import setup, find_packages

setup(
    name="book-cli",
    version="3.0.0",
    description="General-Purpose Book & Media OSINT Search Tool",
    long_description=open("README.md", encoding="utf-8").read(),
    long_description_content_type="text/markdown",
    author="itz0cat",
    url="https://github.com/itz0cat/Book-cli",
    packages=find_packages(),
    py_modules=["main"],
    package_data={"": ["sites.json", "config.json", "config.example.json", "data/*.json"]},
    include_package_data=True,
    install_requires=[
        "rich>=13.0.0",
        "pypdf>=4.0.0"
    ],
    extras_require={
        "autocomplete": ["prompt_toolkit>=3.0.0"],
        "tui": ["textual>=0.40.0"]
    },
    entry_points={
        "console_scripts": [
            "book=main:main",
            "book-cli=main:main"
        ]
    },
    classifiers=[
        "License :: OSI Approved :: MIT License",
        "Programming Language :: Python :: 3",
        "Operating System :: POSIX :: Linux",
        "Operating System :: Android"
    ]
)
