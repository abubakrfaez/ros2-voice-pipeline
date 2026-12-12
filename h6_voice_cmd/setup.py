from setuptools import setup

package_name = 'h6_voice_cmd'

setup(
    name=package_name,
    version='0.0.1',
    packages=[package_name],
    data_files=[
        ('share/ament_index/resource_index/packages', ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='Abubakr Faez',
    maintainer_email='77500170+abubakrfaez@users.noreply.github.com',
    description='Simple voice command listener for TB3 manipulation',
    license='MIT',
    entry_points={
        'console_scripts': [
            'voice_listener = h6_voice_cmd.voice_listener:main',
        ],
    },
)

