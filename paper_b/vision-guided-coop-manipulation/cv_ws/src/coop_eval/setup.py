from setuptools import find_packages, setup

package_name = "coop_eval"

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
    description="Ground-truth recorder, offline evaluation, statistics, plots",
    license="MIT",
    entry_points={"console_scripts": ["record_gt = coop_eval.record_gt:main",
                                      "evaluate = coop_eval.evaluate:main",
                                      "run_parallel = coop_eval.run_parallel:main",
                                      "grasp_window = coop_eval.grasp_window:main",
                                      "headroom = coop_eval.headroom:main",
                                      "preflight = coop_eval.preflight:main"]},
)
