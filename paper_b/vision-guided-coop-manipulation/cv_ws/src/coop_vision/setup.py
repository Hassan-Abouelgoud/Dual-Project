from setuptools import find_packages, setup

package_name = "coop_vision"

setup(
    name=package_name,
    version="0.0.1",
    packages=find_packages(exclude=["test"]),
    data_files=[
        ("share/ament_index/resource_index/packages", ["resource/" + package_name]),
        ("share/" + package_name, ["package.xml"]),
    ],
    install_requires=["setuptools"],
    zip_safe=True,
    maintainer="CSE429 team",
    description="VisionPipeline interface, oracle, baseline, techniques, controllers",
    license="MIT",
    entry_points={"console_scripts": ["debug_view = coop_vision.debug_view:main"]},
)
