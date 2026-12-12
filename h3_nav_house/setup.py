from setuptools import find_packages, setup

package_name = 'h3_nav_house'

setup(
    name=package_name,
    version='0.0.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages',
            ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='Abubakr Faez',
    maintainer_email='77500170+abubakrfaez@users.noreply.github.com',
    description='Placeholder for the Nav2 setup of the house world. No nodes yet.',
    license='MIT',
    extras_require={
        'test': [
            'pytest',
        ],
    },
    entry_points={
        'console_scripts': [
        ],
    },
)
