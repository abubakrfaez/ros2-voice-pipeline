from setuptools import setup

package_name = 'h3_place_server'

setup(
    name=package_name,
    version='0.0.1',
    packages=[package_name],
    data_files=[
        ('share/ament_index/resource_index/packages', ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        ('share/' + package_name + '/config', ['config/places.yaml']),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='Abubakr Faez',
    maintainer_email='77500170+abubakrfaez@users.noreply.github.com',
    description='Place name -> PoseStamped service for H3 Navigation',
    license='MIT',
    entry_points={
        'console_scripts': [
            'place_server_node = h3_place_server.place_server_node:main',
        ],
    },
)
