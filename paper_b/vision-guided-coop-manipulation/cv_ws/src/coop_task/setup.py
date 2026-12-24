from setuptools import find_packages, setup

package_name = "coop_task"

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
    description="Phase state machine, barriers, trial reset, experiment runner, logging",
    license="MIT",
    entry_points={"console_scripts": ["reset_trial = coop_task.sim_control:main", "env_check = coop_task.env_check:main",
                                      "image_degrader = coop_task.image_degrader:main",
                                      "make_start_poses = coop_task.start_poses:main",
                                      "condition_check = coop_task.condition_check:main",
                                      "run_experiment = coop_task.run_experiment:main"]},
)
