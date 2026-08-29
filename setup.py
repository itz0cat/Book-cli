from setuptools import setup, find_packages

setup(
    name="book-cli",
    version="5.0.0",
    description="Multi-Source Book & Document Search Tool",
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
        "pypdf>=4.0.0",
        "aiohttp>=3.9.0",
        "beautifulsoup4>=4.12.0"
    ],
    extras_require={
        "reader": ["ebooklib>=0.18", "pymupdf>=1.23.0"],
        "tts": ["edge-tts>=6.1.0"]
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
