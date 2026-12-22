from glob import glob
from setuptools import find_packages, setup

package_name = 'paper_a_detector'

setup(
    name=package_name,
    version='0.1.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages', ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        ('share/' + package_name + '/launch', glob('launch/*.py')),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='Person 2',
    maintainer_email='you@example.com',
    description='Paper A: object detection node for a simulated TurtleBot3 camera',
    license='Apache-2.0',
    entry_points={
        'console_scripts': [
            'detector_node = paper_a_detector.detector_node:main',
        ],
    },
)
