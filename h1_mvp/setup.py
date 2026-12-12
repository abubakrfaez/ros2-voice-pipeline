from glob import glob

from setuptools import setup, find_packages

package_name = 'h1_mvp'

setup(
    name=package_name,
    version='0.0.1',
    packages=find_packages(),  # يضمن تضمين h1_mvp/
    data_files=[
        ('share/ament_index/resource_index/packages', ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        ('share/' + package_name + '/launch', glob('launch/*.launch.py')),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='you',
    maintainer_email='you@example.com',
    description='H1 MVP mock: intent/task/vision nodes with String topics',
    license='Apache-2.0',
    entry_points={
        'console_scripts': [
            'intent_node = h1_mvp.intent_node:main',
            'task_node = h1_mvp.task_node:main',
            'vision_node = h1_mvp.vision_node:main',
        ],
    },
)

