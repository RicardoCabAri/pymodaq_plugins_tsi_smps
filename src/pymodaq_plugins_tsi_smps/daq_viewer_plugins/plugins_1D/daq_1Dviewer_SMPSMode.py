import numpy as np

from pymodaq_utils.utils import ThreadCommand
from pymodaq_data.data import DataToExport, Axis
from pymodaq_gui.parameter import Parameter

from pymodaq.control_modules.viewer_utility_classes import DAQ_Viewer_base, comon_parameters, main
from pymodaq.utils.data import DataFromPlugins

from pymodaq_plugins_tsi_smps.hardware.tsi3082 import TSI3082_Wrapper, ScanParameters

class DAQ_1DViewer_SMPSMode(DAQ_Viewer_base):
    """ Instrument plugin class for a 1D viewer.
    
    This object inherits all functionalities to communicate with PyMoDAQ’s DAQ_Viewer module through inheritance via
    DAQ_Viewer_base. It makes a bridge between the DAQ_Viewer module and the Python wrapper of a particular instrument.

    TODO Complete the docstring of your plugin with:
        * The set of instruments that should be compatible with this instrument plugin.
        * With which instrument it has actually been tested.
        * The version of PyMoDAQ during the test.
        * The version of the operating system.
        * Installation instructions: what manufacturer’s drivers should be installed to make it run?

    Attributes:
    -----------
    controller: object
        The particular object that allow the communication with the hardware, in general a python wrapper around the
         hardware library.
         
    # TODO add your particular attributes here if any

    """
    params = comon_parameters+[
        {'title': 'Instrument USB IP:', 'name': 'instrument_ip', 'type': 'list', 'limits': TSI3082_Wrapper.get_available_devices(), 'value': '169.254.238.237',},
        {'title': 'Sheath Flow (L/min):', 'name': 'sheath_flow', 'type': 'float', 'limits': [0.1, 30.0], 'value': '15.0',},
        {'title': 'Time resolution (ms):', 'name': 't_res', 'type': 'int', 'limits': [20, 20], 'value': '20',},        
        {'title': 'Up-scan ramp time (ms):', 'name': 't_up', 'type': 'int', 'limits': [0, 300000], 'value': '1000',},
        {'title': 'Down-scan ramp time (ms):', 'name': 't_down', 'type': 'int', 'limits': [0.0, 300000], 'value': '0.0',},         
        {'title': 'Initial DMA Voltage (V):', 'name': 'v_min', 'type': 'int', 'limits': [0.0, 10000.0], 'value': '0.0',},        
        {'title': 'Final DMA Voltage (V):', 'name': 'v_max', 'type': 'int', 'limits': [0.0, 10000.0], 'value': '0.0',},               
        {'title': 'DMA Polarity:', 'name': 'polarity', 'type': 'list', 'limits': ['negative', 'no voltage', 'positive'], 'value': 'positive',},               
        ]


# class ScanParameters(NamedTuple):
#     """SMPS scan parameters, as read and written by :attr:`TSI3082.scan_parameters`."""
#     #: time resolution in ms (fixed at 20 ms by the instrument)
#     t_res: int
#     #: time the voltage is held at ``v_min``, in ms (0 to 10000)
#     t_low: int
#     #: up-scan ramp time in ms (0 to 300000)
#     t_up: int
#     #: time the voltage is held at ``v_max``, in ms (0 to 10000)
#     t_high: int
#     #: down-scan ramp time in ms (0 to 300000)
#     t_down: int
#     #: starting DMA voltage in V
#     v_min: float
#     #: ending DMA voltage in V (up to 10000)
#     v_max: float
#     #: -1 = negative, 0 = no voltage, 1 = positive
#     polarity: int

    def commit_settings(self, param: Parameter):
        """Apply the consequences of a change of value in the detector settings

        Parameters
        ----------
        param: Parameter
            A given parameter (within detector_settings) whose value has been changed by the user
        """
        if param.name() == 'sheath_flow':
            self.controller.sheath_flow = param.value()
        elif param.name() == 'v_min':
            self.controller.dma_voltage = param.value()
        elif param.name() == 'v_max':
            self.controller.dma_voltage = param.value()
        elif param.name() == 'polarity':
            self.controller.dma_polarity = param.value()
        else:
            pass



    def ini_attributes(self):
        self.controller: TSI3082_Wrapper = None
        self.x_axis = None

    def ini_detector(self, controller=None):
        """Detector communication initialization

        Parameters
        ----------
        controller: (object)
            custom object of a PyMoDAQ plugin (Slave case). None if only one actuator/detector by controller
            (Master case)

        Returns
        -------
        info: str
        initialized: bool
            False if initialization failed otherwise True
        """

        if self.is_master:  
            self.params.child('instrument_ip').setLimits(TSI3082_Wrapper.get_available_devices())
            ip = self.params.child('instrument_ip').value()
            self.controller = TSI3082_Wrapper(ip=ip)  
            self.controller.control_mode = 'OPEN'
            initialized = True
        else:
            self.controller = controller
            initialized = True


        ## TODO for your custom plugin
        # get the x_axis (you may want to to this also in the commit settings if x_axis may have changed
        data_x_axis = self.controller.your_method_to_get_the_x_axis()  # if possible
        self.x_axis = Axis(data=data_x_axis, label='', units='', index=0)

        # TODO for your custom plugin. Initialize viewers pannel with the future type of data
        self.dte_signal_temp.emit(DataToExport(name='myplugin',
                                               data=[DataFromPlugins(name='Mock1',
                                                                     data=[np.array([0., 0., ...]),
                                                                           np.array([0., 0., ...])],
                                                                     dim='Data1D', labels=['Mock1', 'label2'],
                                                                     axes=[self.x_axis])]))

        info = "TSI 3082 DMA initialized"
        return info, initialized
    
    def close(self):
        """Terminate the communication protocol"""
        if self.is_master and self.controller is not None:
             self.controller.close_communication()  
            

    def grab_data(self, Naverage=1, **kwargs):
        """Start a grab from the detector

        Parameters
        ----------
        Naverage: int
            Number of hardware averaging (if hardware averaging is possible, self.hardware_averaging should be set to
            True in class preamble and you should code this implementation)
        kwargs: dict
            others optionals arguments
        """
        ## TODO for your custom plugin: you should choose EITHER the synchrone or the asynchrone version following

        ##synchrone version (blocking function)
        data_tot = self.controller.your_method_to_start_a_grab_snap()
        self.dte_signal.emit(DataToExport('myplugin',
                                          data=[DataFromPlugins(name='Mock1', data=data_tot,
                                                                dim='Data1D', labels=['dat0', 'data1'],
                                                                axes=[self.x_axis])]))

        ##asynchrone version (non-blocking function with callback)
        self.controller.your_method_to_start_a_grab_snap(self.callback)
        #########################################################

    def callback(self):
        """optional asynchrone method called when the detector has finished its acquisition of data"""
        data_tot = self.controller.your_method_to_get_data_from_buffer()
        self.dte_signal.emit(DataToExport('myplugin',
                                          data=[DataFromPlugins(name='Mock1', data=data_tot,
                                                                dim='Data1D', labels=['dat0', 'data1'])]))

    def stop(self):
        """Stop the current grab hardware wise if necessary"""
        self.controller.abort_scan()  
        self.emit_status(ThreadCommand('Update_Status', ['Scan aborted']))
        return ''



if __name__ == '__main__':
    main(__file__)
