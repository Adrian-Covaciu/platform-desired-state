from constructs import Construct
from state_generator.imports import k8s
from state_generator.models import Workload


class K8sWorkload(Construct):
    def __init__(self, scope: Construct, id: str, *, workload: Workload):
        super().__init__(scope, id)
        ports = (
            [k8s.ContainerPort(container_port=workload.container_port)]
            if workload.container_port
            else None
        )
        env_vars = (
            [
                k8s.EnvVar(name=k, value=str(v))
                for k, v in workload.env_variables.items()
            ]
            if workload.env_variables
            else None
        )
        volume_mounts = (
            [
                k8s.VolumeMount(
                    name=workload.name,
                    sub_path=item["file_name"],
                    mount_path=item["mount_path_prefix"] + item["file_name"],
                )
                for item in workload.config_map
            ]
            if workload.config_map
            else None
        )
        security_context = k8s.SecurityContext(
            allow_privilege_escalation=False,
            capabilities=k8s.Capabilities(drop=["ALL"]),
            read_only_root_filesystem=True,
        )
        self.container = k8s.Container(
            name=workload.name,
            image=workload.image,
            ports=ports,
            env=env_vars,
            volume_mounts=volume_mounts,
            image_pull_policy="Always",
            security_context=security_context,
        )


class Api(K8sWorkload):
    def __init__(
        self, scope: Construct, id: str, *, workload: Workload, service_namespace: str
    ):
        super().__init__(scope, id, workload=workload)
        k8s.KubeDeployment(
            self,
            "deployment",
            metadata=k8s.ObjectMeta(
                name=workload.name,
                namespace=service_namespace,
                labels={"app": workload.name},
            ),
            spec=k8s.DeploymentSpec(
                replicas=workload.replicas,
                selector=k8s.LabelSelector(match_labels={"app": workload.name}),
                template=k8s.PodTemplateSpec(
                    metadata=k8s.ObjectMeta(
                        labels={"app": workload.name},
                    ),
                    spec=k8s.PodSpec(
                        containers=[self.container],
                        volumes=[
                            k8s.Volume(
                                name=workload.name,
                                config_map=k8s.ConfigMapVolumeSource(
                                    name=workload.name,
                                ),
                            )
                        ],
                        security_context=k8s.PodSecurityContext(
                            seccomp_profile=k8s.SeccompProfile(type="RuntimeDefault")
                        ),
                    ),
                ),
            ),
        )
        k8s.KubeService(
            self,
            "service",
            metadata=k8s.ObjectMeta(
                name=workload.name,
                namespace=service_namespace,
                labels={"app": workload.name},
            ),
            spec=k8s.ServiceSpec(
                type="ClusterIP",
                ports=[
                    k8s.ServicePort(
                        port=workload.service_port,
                        target_port=k8s.IntOrString.from_number(
                            workload.container_port
                        ),
                    )
                ],
                selector={"app": workload.name},
            ),
        )
        if workload.config_map:
            k8s.KubeConfigMap(
                self,
                "config",
                metadata=k8s.ObjectMeta(
                    name=workload.name, namespace=service_namespace
                ),
                data={
                    item["file_name"]: item["content"] for item in workload.config_map
                },
            )


class CronJob(K8sWorkload):
    def __init__(
        self, scope: Construct, id: str, *, workload: Workload, service_namespace: str
    ):
        super().__init__(scope, id, workload=workload)
        k8s.KubeCronJob(
            self,
            "cronjob",
            metadata=k8s.ObjectMeta(name=workload.name, namespace=service_namespace),
            spec=k8s.CronJobSpec(
                schedule=workload.schedule,
                job_template=k8s.JobTemplateSpec(
                    spec=k8s.JobSpec(
                        template=k8s.PodTemplateSpec(
                            spec=k8s.PodSpec(
                                containers=[self.container],
                                restart_policy="OnFailure",
                            )
                        )
                    )
                ),
            ),
        )
