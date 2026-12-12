from glob import glob

from setuptools import setup

package_name = 'h5_house_sim'

setup(
    name=package_name,
    version='0.0.1',
    packages=[package_name],
    data_files=[
        ('share/ament_index/resource_index/packages', ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        ('share/' + package_name + '/launch', glob('launch/*.launch.py')),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='Abubakr Faez',
    maintainer_email='77500170+abubakrfaez@users.noreply.github.com',
    description='A view of the house from above with a simulated robot that answers the navigate_to_pose action.',
    license='MIT',
    tests_require=['pytest'],
    entry_points={
        'console_scripts': [
            'house_sim = h5_house_sim.house_sim_node:main',
        ],
    },
)
